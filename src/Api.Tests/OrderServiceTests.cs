using Microsoft.Extensions.Configuration;
using CloudNativeApp.Services;
namespace CloudNativeApp.Tests;
public class OrderServiceTests
{
    private static OrderService MakeService()
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ConnectionStrings:DefaultConnection"] = "Host=test"
            })
            .Build();
        return new OrderService(config, new TaxService(), null!);
    }
    // Guarantee: OrderService.Calculate(price, qty) returns SubTotal = price * qty.
    // Guarantee: OrderService.Calculate(price, qty) returns as TaxAmount the tax on SubTotal with the fraction truncated.
    // Guarantee: OrderService.Calculate(price, qty) returns TotalAmount = SubTotal + TaxAmount.
    // Guarantee: OrderService.Calculate sets IsHighAmount to true when TotalAmount exceeds 1,000,000 yen.
    [Theory]
    [InlineData(1000,   1,   1000,  100,   1100, false)]
    [InlineData(85000, 12, 1020000, 102000, 1122000, true)]
    [InlineData(100000, 11, 1100000, 110000, 1210000, true)]
    [InlineData(11,     1,    11,    1,      12, false)]
    public void Calculate_ReturnsCorrectValues(
        decimal price, int qty,
        decimal expectedSub, decimal expectedTax, decimal expectedTotal,
        bool expectedIsHigh)
    {
        var svc = MakeService();
        var result = svc.Calculate(price, qty);
        Assert.Equal(expectedSub,    result.SubTotal);
        Assert.Equal(expectedTax,    result.TaxAmount);
        Assert.Equal(expectedTotal,  result.TotalAmount);
        Assert.Equal(expectedIsHigh, result.IsHighAmount);
    }
    // Guarantee: OrderService.Calculate sets IsHighAmount to false when TotalAmount is exactly 1,000,000 yen, because the condition is "more than", not "at least".
    [Fact]
    public void Calculate_IsHighAmount_False_WhenTotalIsExactlyOneMillion()
    {
        var svc = MakeService();
        var result = svc.Calculate(909091, 1);
        Assert.Equal(1_000_000m, result.TotalAmount);
        Assert.False(result.IsHighAmount);
    }
    // Guarantee: OrderService.Calculate computes the tax amount by truncation, not by rounding half up.
    [Fact]
    public void Calculate_Tax_IsFloored_NotRounded()
    {
        var svc = MakeService();
        var result = svc.Calculate(5, 1);
        Assert.Equal(0m, result.TaxAmount);
        Assert.Equal(5m, result.TotalAmount);
    }
    // Guarantee: OrderService.Calculate(price, qty) returns SubTotal = price * qty.
    [Fact]
    public void Calculate_SubTotal_IsPrice_MultipliedBy_Qty()
    {
        var svc = MakeService();
        var result = svc.Calculate(500, 7);
        Assert.Equal(3500m, result.SubTotal);
    }

    // Guarantee: The OrderService constructor throws InvalidOperationException when ConnectionStrings:DefaultConnection is not in the configuration.
    [Fact]
    public void Constructor_MissingDefaultConnectionString_ThrowsInvalidOperationException()
    {
        var config = new ConfigurationBuilder().Build();
        Assert.Throws<InvalidOperationException>(
            () => new OrderService(config, new TaxService(), null!));
    }
}
