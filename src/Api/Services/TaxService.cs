namespace CloudNativeApp.Services;

public class TaxService
{
    // Tax rate. Public so tests can use it to calculate expected values.
    public const decimal TaxRate = 0.1m;

    /// <summary>
    /// Calculates the consumption tax. Fractions are truncated (never rounded half up or rounded up).
    /// </summary>
    public decimal Calculate(decimal subTotal)
        => Math.Floor(subTotal * TaxRate);
}
