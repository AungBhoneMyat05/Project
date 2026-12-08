namespace RideNow.Domain
{
    public class VoucherUsage : BaseDomainModel
    {
        public string UserId { get; set; } = string.Empty; // Changed to string for Identity GUIDs
        public int VoucherId { get; set; }
        public DateTime UsedDate { get; set; }
        public int RideRequestId { get; set; }

        public virtual Voucher? Voucher { get; set; }
        public virtual RideRequest? RideRequest { get; set; }
    }
}