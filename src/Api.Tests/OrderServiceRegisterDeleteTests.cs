using System.Runtime.CompilerServices;
using Microsoft.Extensions.Configuration;
using CloudNativeApp.Services;

namespace CloudNativeApp.Tests;

// Domain rule tests of OrderService.RegisterOrderAsync / DeleteOrderAsync.
// On the premise that only the 2 actions "register" and "cancel" exist and modification (update) is not allowed,
// DB access (tied directly to Npgsql) is replaced with an in-memory implementation of IOrderRepository.
public class OrderServiceRegisterDeleteTests
{
    // In-memory repository for tests that imitates the transactions of the real DB
    // (register + reduce stock / cancel + restore stock, each as one operation). When ThrowOnRegister is set,
    // it undoes the changes made and then throws, like a real transaction that fails midway.
    private class FakeOrderRepository : IOrderRepository
    {
        public Dictionary<string, int> Stock { get; } = new();
        public Dictionary<string, (string ItemName, int Qty)> Orders { get; } = new();
        public decimal? LastRegisteredTotalAmount { get; private set; }
        public bool ThrowOnRegister { get; set; }

        public Task<bool> RegisterOrderAsync(CreateOrderRequest req, DateTime orderDate, decimal totalAmount)
        {
            var stockBefore = Stock.TryGetValue(req.ItemName, out var current) ? current : 0;

            // Operations in the transaction: register the order + reduce stock
            Orders[req.OrderNo] = (req.ItemName, req.Qty);
            Stock[req.ItemName] = stockBefore - req.Qty;

            if (ThrowOnRegister)
            {
                // Rollback: undo all changes made, then propagate the exception
                Orders.Remove(req.OrderNo);
                Stock[req.ItemName] = stockBefore;
                throw new InvalidOperationException("simulated register failure");
            }

            LastRegisteredTotalAmount = totalAmount;
            return Task.FromResult(true);
        }

        public Task<bool> DeleteOrderAsync(string orderNo)
        {
            if (!Orders.TryGetValue(orderNo, out var order))
            {
                return Task.FromResult(false);
            }

            var stockBefore = Stock.TryGetValue(order.ItemName, out var current) ? current : 0;
            Stock[order.ItemName] = stockBefore + order.Qty;
            Orders.Remove(orderNo);
            return Task.FromResult(true);
        }
    }

    private static (OrderService Service, FakeOrderRepository Repository) MakeService()
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ConnectionStrings:DefaultConnection"] = "Host=test"
            })
            .Build();
        var repository = new FakeOrderRepository();
        var service = new OrderService(config, new TaxService(), null!, repository);
        return (service, repository);
    }

    // Guarantee: RegisterOrderAsync decreases the stock by the registered quantity.
    [Fact]
    public async Task RegisterOrderAsync_DecrementsStock_ByOrderedQty()
    {
        var (service, repo) = MakeService();
        repo.Stock["ボールペン"] = 100;
        var req = new CreateOrderRequest("O-001", "得意先A", 1, "ボールペン", 100m, 5);

        var result = await service.RegisterOrderAsync(req);

        Assert.True(result);
        Assert.Equal(95, repo.Stock["ボールペン"]);
    }

    // Guarantee: The total amount recorded by RegisterOrderAsync matches the tax calculation of TaxService.Calculate.
    [Fact]
    public async Task RegisterOrderAsync_TotalAmount_MatchesTaxServiceCalculation()
    {
        var (service, repo) = MakeService();
        repo.Stock["ノート"] = 50;
        var req = new CreateOrderRequest("O-002", "得意先B", 1, "ノート", 1000m, 3);

        await service.RegisterOrderAsync(req);

        var expectedSubTotal = 1000m * 3;
        var expectedTotal = expectedSubTotal + new TaxService().Calculate(expectedSubTotal);
        Assert.Equal(expectedTotal, repo.LastRegisteredTotalAmount);
    }

    // Guarantee: When an exception occurs while RegisterOrderAsync is registering an order, neither the stock nor the order is changed, because registration and stock decrease are treated as a single transaction.
    // Guarantee: When an exception occurs while RegisterOrderAsync is registering an order, the exception propagates to the caller as is.
    [Fact]
    public async Task RegisterOrderAsync_WhenExceptionOccurs_RollsBack_StockAndOrderUnchanged()
    {
        var (service, repo) = MakeService();
        repo.Stock["消しゴム"] = 20;
        repo.ThrowOnRegister = true;
        var req = new CreateOrderRequest("O-003", "得意先C", 1, "消しゴム", 50m, 2);

        await Assert.ThrowsAsync<InvalidOperationException>(() => service.RegisterOrderAsync(req));

        Assert.Equal(20, repo.Stock["消しゴム"]);
        Assert.False(repo.Orders.ContainsKey("O-003"));
    }

    // Guarantee: When the target order exists, DeleteOrderAsync restores the stock by its quantity, then deletes the order and returns true.
    [Fact]
    public async Task DeleteOrderAsync_WhenOrderExists_RestoresStock_AndDeletesOrder()
    {
        var (service, repo) = MakeService();
        repo.Stock["定規"] = 30;
        await service.RegisterOrderAsync(new CreateOrderRequest("O-004", "得意先D", 1, "定規", 100m, 4));
        Assert.Equal(26, repo.Stock["定規"]); // stock is reduced right after registering

        var result = await service.DeleteOrderAsync("O-004");

        Assert.True(result);
        Assert.Equal(30, repo.Stock["定規"]);
        Assert.False(repo.Orders.ContainsKey("O-004"));
    }

    // Guarantee: When the target order does not exist, DeleteOrderAsync changes neither the stock nor the orders and returns false.
    [Fact]
    public async Task DeleteOrderAsync_WhenOrderDoesNotExist_ReturnsFalse_AndDoesNotChangeStock()
    {
        var (service, repo) = MakeService();
        repo.Stock["ホチキス"] = 10;

        var result = await service.DeleteOrderAsync("NOT-EXIST");

        Assert.False(result);
        Assert.Equal(10, repo.Stock["ホチキス"]);
    }

    // Architectural rule: "there is no update (PUT/PATCH) endpoint, and everything is done with
    // the 2 actions register (POST) and cancel (DELETE)". Checked from the endpoint definitions
    // in Program.cs. The existing Program.cs itself is not changed.
    // Guarantee: Order operations consist of only two actions, registration (POST /orders) and cancellation (DELETE /orders/{orderNo}), and there is no PUT or PATCH endpoint for updates.
    [Fact]
    public void ProgramCs_HasNoUpdateEndpoints_OnlyRegisterAndDeleteActionsExist()
    {
        var programPath = Path.GetFullPath(
            Path.Combine(Path.GetDirectoryName(GetThisFilePath())!, "..", "Api", "Program.cs"));
        var source = File.ReadAllText(programPath);

        Assert.DoesNotContain("MapPut(", source);
        Assert.DoesNotContain("MapPatch(", source);
        Assert.Contains("MapPost(\"/orders\"", source);
        Assert.Contains("MapDelete(\"/orders/{orderNo}\"", source);
    }

    private static string GetThisFilePath([CallerFilePath] string path = "") => path;
}
