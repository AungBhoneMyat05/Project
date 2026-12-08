//namespace RideNow.Domain
//{
//    public class Vehicle : BaseDomainModel
//    {
//        public string? LicensePlateNumber { get; set; }
//        public string? Model { get; set; }
//        public int Capacity { get; set; }
//        public string? VehicleStatus { get; set; }
//        public int VehicleTypeId { get; set; }
//        public int DriverId { get; set; }
//        public int BookingId { get; set; }
//    }
//}
using System.ComponentModel.DataAnnotations; // Required for validation
using System.ComponentModel.DataAnnotations.Schema;

namespace RideNow.Domain
{
    public class Vehicle : BaseDomainModel
    {
        public string? LicensePlateNumber { get; set; }
        public string? Make { get; set; }  // e.g. Toyota
        public string? Model { get; set; }
        public string? Color { get; set; }
        public int Capacity { get; set; }
        public int Year { get; set; }
        public decimal RentalPrice { get; set; } // This is "Price ($)"
        public string? VehicleStatus { get; set; }
        public int VehicleTypeId { get; set; }
        public int DriverId { get; set; }
        [ForeignKey("DriverId")]
        public virtual DriverDetails? Driver { get; set; }
        //public int BookingId { get; set; }
    }
}
