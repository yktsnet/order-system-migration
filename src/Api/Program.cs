using Amazon.S3;
using CloudNativeApp.Services;
var builder = WebApplication.CreateBuilder(args);
// --- Common settings ---
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
// CORS: allow requests from React (port 5173)
builder.Services.AddCors(options => {
    options.AddDefaultPolicy(policy => {
        var origins = builder.Configuration
            .GetSection("AllowedOrigins")
            .Get<string[]>() ?? ["http://localhost:5173"];
        policy.WithOrigins(origins).AllowAnyMethod().AllowAnyHeader();
    });
});
// --- Service / DB settings ---
builder.Services.AddScoped<TaxService>();
builder.Services.AddScoped<OrderService>();
builder.Services.AddSingleton<IAmazonS3>(sp => {
    var serviceUrl = builder.Configuration["AWS:ServiceURL"] ?? "http://localhost:4566";
    var config = new AmazonS3Config { ServiceURL = serviceUrl, ForcePathStyle = true };
    return new AmazonS3Client("test", "test", config);
});
// HttpClient for the Agent proxy (sockets are reused through IHttpClientFactory)
builder.Services.AddHttpClient("agent", c => {
    var agentUrl = builder.Configuration["AgentBaseUrl"] ?? "http://agent:8001/";
    c.BaseAddress = new Uri(agentUrl);
});
var app = builder.Build();
app.UseCors();
app.UseDefaultFiles();
app.UseStaticFiles();
app.UseSwagger(options => {
    options.RouteTemplate = "api-docs/{documentName}/swagger.json";
});
app.UseSwaggerUI(options => {
    options.RoutePrefix = "api-docs";
    options.SwaggerEndpoint("/api-docs/v1/swagger.json", "CloudNativeApp v1");
});
// --- Endpoint definitions ---
// 1. Get the category master
app.MapGet("/categories", async (OrderService service) => {
    var categories = await service.GetCategoriesAsync();
    return Results.Ok(categories);
});
// 2. Get the order history (with filters)
app.MapGet("/orders", async (
    OrderService service,
    string? customerName,
    int? categoryId,
    string? itemName,
    DateTime? from,
    DateTime? to) =>
{
    var filter = new OrderFilterParams(customerName, categoryId, itemName, from, to);
    var orders = await service.GetOrdersAsync(filter);
    return Results.Ok(orders);
});
// 3. Export the order history as CSV
app.MapGet("/orders/export", async (
    OrderService service,
    string? customerName,
    int? categoryId,
    string? itemName,
    DateTime? from,
    DateTime? to) =>
{
    var filter = new OrderFilterParams(customerName, categoryId, itemName, from, to);
    var csvBytes = await service.GetOrdersCsvAsync(filter);
    return Results.File(csvBytes, "text/csv; charset=utf-8", "orders.csv");
});
// 4. Register an order
app.MapPost("/orders", async (CreateOrderRequest req, OrderService service) => {
    try {
        var success = await service.RegisterOrderAsync(req);
        return success ? Results.Ok("登録完了") : Results.BadRequest("登録失敗");
    } catch (Exception ex) {
        return Results.Problem(ex.Message);
    }
});
// /chat -> Python Agent proxy (through IHttpClientFactory)
app.MapPost("/chat", async (HttpContext ctx, IHttpClientFactory factory) => {
    var client = factory.CreateClient("agent");
    var body = await new StreamReader(ctx.Request.Body).ReadToEndAsync();
    var resp = await client.PostAsync(
        "chat",
        new StringContent(body, System.Text.Encoding.UTF8, "application/json")
    );
    var result = await resp.Content.ReadAsStringAsync();
    return Results.Content(result, "application/json");
});
// 5. Cancel an order
app.MapDelete("/orders/{orderNo}", async (string orderNo, OrderService service) => {
    try {
        var success = await service.DeleteOrderAsync(orderNo);
        return success ? Results.Ok() : Results.NotFound();
    } catch (Exception ex) {
        return Results.Problem(ex.Message);
    }
});
app.MapFallbackToFile("index.html");
app.Run();
