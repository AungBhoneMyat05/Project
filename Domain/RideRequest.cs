//using System;
//using System.ComponentModel.DataAnnotations;

//namespace RideNow.Domain
//{
//    public class RideRequest
//    {
//        public int Id { get; set; }
//        // Add to RideRequest.cs
//        public int? BookingId { get; set; }

//        // Who booked the ride?
//        public string CustomerId { get; set; }
//        public User Customer { get; set; }

//        // Who is driving? (Null at first, until a driver accepts)
//        public string? DriverId { get; set; }
//        public User? Driver { get; set; }

//        [Required]
//        public string PickupLocation { get; set; }

//        [Required]
//        public string DropoffLocation { get; set; }

//        public decimal Price { get; set; }

//        // Status: "Pending", "Accepted", "Completed", "Cancelled"
//        public string Status { get; set; } = "Pending";

//        public DateTime RequestTime { get; set; } = DateTime.Now;
//        public string RequestedCarType { get; set; } = "Standard"; // e.g. "Standard", "Premium", "Van"
//    }
//}
using System;
using System.ComponentModel.DataAnnotations;

namespace RideNow.Domain
{
    public class RideRequest
    {
        public int Id { get; set; }
        public int? BookingId { get; set; }

        // Simple string IDs - NO foreign key relationships
        public string? CustomerId { get; set; }
        public string? DriverId { get; set; }

        // ❌ REMOVE these navigation properties:
        // public User Customer { get; set; }
        // public User? Driver { get; set; }

        [Required]
        public string? PickupLocation { get; set; }

        [Required]
        public string? DropoffLocation { get; set; }

        public decimal Price { get; set; }
        public string Status { get; set; } = "Pending";
        public DateTime RequestTime { get; set; } = DateTime.Now;
        public string RequestedCarType { get; set; } = "Standard";
        // Links multiple vehicles to one main order
        public string? GroupBookingId { get; set; }

        // Helps identify if this is a "Parent" or "Child" request (optional but helpful)
        public bool IsGroupLeader { get; set; } = false;
        
    }
}