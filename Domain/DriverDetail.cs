using RideNow.Data;
using System.ComponentModel.DataAnnotations.Schema;

namespace RideNow.Domain
{
    public class DriverDetails : BaseDomainModel
    {
        public string? LicenseNumber { get; set; }
        public string? DriverStatus { get; set; }
        public string UserId { get; set; }
        [ForeignKey("UserId")] // <--- ADD THIS LINE
        public RideNowUser? User { get; set; }
        public int? VehicleId { get; set; }
        [ForeignKey("VehicleId")]
        public virtual Vehicle? Vehicle { get; set; }
    }
}
