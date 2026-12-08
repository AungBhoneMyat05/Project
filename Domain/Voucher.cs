namespace RideNow.Domain
{
    public class Voucher : BaseDomainModel
    {
        public string Code { get; set; } = "";
        public string Description { get; set; } = "";
        public decimal DiscountAmount { get; set; }
        public int? DiscountPercentage { get; set; }
        public DateTime ExpiryDate { get; set; }
        public bool IsActive { get; set; } = true;
        public int MaxUsageCount { get; set; } = 1; // How many times total this voucher can be used
        public int CurrentUsageCount { get; set; } = 0;
        public string? VoucherType { get; set; } // "FixedAmount" or "Percentage"
        public decimal? MinimumPurchaseAmount { get; set; }
        public int MaxUsagePerUser { get; set; } = 1; // Default to 1 (Single Use)
    }
}