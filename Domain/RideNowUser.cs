//using Microsoft.AspNetCore.Identity;

//namespace RideNow.Data
//{
//    // Add profile data for application users by adding properties to the ApplicationUser class
//    public class RideNowUser : IdentityUser
//    {
//        public string? FirstName { get; set; }
//        public string? LastName { get; set; }


//    }
//}

using Microsoft.AspNetCore.Identity;

namespace RideNow.Domain
{
    // Add profile data for application users by adding properties to the ApplicationUser class
    public class RideNowUser : IdentityUser
    {
        public string? FirstName { get; set; }
        public string? LastName { get; set; }
        public int? CarModelId { get; set; }
        public CarModel? CarModel { get; set; }
        public DateTime DateCreated { get; set; } = DateTime.Now;
        public string? Role { get; set; }
        public string? ProfilePictureUrl { get; set; } // Nullable, holds path like "/images/profiles/abc.jpg"
                                                       // ✅ NEW: Add these so we know what car the driver has
        public string? VehicleType { get; set; } // "Van", "Standard", "Premium"
        public string? VehicleModel { get; set; } // "Toyota HiAce", "Honda Civic"
        public int SeatCapacity { get; set; } = 4; // Default to 4 seats
    }
}
