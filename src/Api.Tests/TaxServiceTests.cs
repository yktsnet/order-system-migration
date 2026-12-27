using CloudNativeApp.Services;

namespace CloudNativeApp.Tests;

// Unit tests for TaxService.Calculate. Covers truncation of fractions and boundary values.
public class TaxServiceTests
{
    // Guarantee: TaxService.Calculate returns 0 when subTotal is 0.
    [Fact]
    public void Calculate_ZeroSubTotal_ReturnsZero()
    {
        var svc = new TaxService();
        Assert.Equal(0m, svc.Calculate(0m));
    }

    // Guarantee: TaxService.Calculate computes the consumption tax by truncating the fractional part of subTotal * TaxRate, never rounding half up or rounding up, including at boundary values such as exact multiples where nothing is truncated.
    [Theory]
    [InlineData(9, 0)]      // 9 * 0.1 = 0.9  -> truncated to 0
    [InlineData(10, 1)]     // 10 * 0.1 = 1.0 -> exactly 1 (no truncation)
    [InlineData(11, 1)]     // 11 * 0.1 = 1.1 -> truncated to 1
    [InlineData(19, 1)]     // 19 * 0.1 = 1.9 -> truncated to 1
    [InlineData(999, 99)]   // 999 * 0.1 = 99.9 -> truncated to 99
    [InlineData(1000, 100)] // 1000 * 0.1 = 100.0 -> exactly 100
    public void Calculate_FloorsFractionalYen_DoesNotRound(decimal subTotal, decimal expectedTax)
    {
        var svc = new TaxService();
        Assert.Equal(expectedTax, svc.Calculate(subTotal));
    }

    // Guarantee: TaxService.Calculate truncates a fraction below 1 yen to 0 yen as well, such as 0.5 yen of tax on 5 yen.
    [Fact]
    public void Calculate_SmallSubTotal_LessThanOneYenTax_FlooredToZero()
    {
        var svc = new TaxService();
        // 5 * 0.1 = 0.5 -> rounding half up would give 1 yen, but the business rule is truncation, so 0 yen
        Assert.Equal(0m, svc.Calculate(5m));
    }

    // Guarantee: TaxService.TaxRate is exposed as a public const decimal, so callers can reference it to compute expected values on their own.
    [Fact]
    public void Calculate_UsesPublicTaxRate_ForExpectedValueCalculation()
    {
        var svc = new TaxService();
        var subTotal = 12345m;
        var expected = Math.Floor(subTotal * TaxService.TaxRate);
        Assert.Equal(expected, svc.Calculate(subTotal));
    }
}
