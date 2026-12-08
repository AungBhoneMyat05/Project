namespace RideNow.Domain
{
    public class Payment : BaseDomainModel
    {
        public string? TransactionReference { get; set; }
        public decimal Amount { get; set; }
        public string? PaymentMethod { get; set; }
        public DateTime PaymentTime { get; set; }
        public string? PaymentStatus { get; set; }
        public decimal Discount { get; set; }
        public int BookingId { get; set; }
        public string PaymentType { get; set; } = "SingleRide"; // Values: "SingleRide", "GroupBooking", "MonthlyPlan"
    }
}
