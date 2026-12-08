using System.ComponentModel.DataAnnotations;

namespace RideNow.Domain
{
    public class Review : BaseDomainModel
    {
        // ❌ Removed 'Id', 'DateCreated', etc. because BaseDomainModel handles them.

        [Required]
        public int RideRequestId { get; set; } // Links to the specific trip

        public string ReviewerId { get; set; } = ""; // Customer's User ID (GUID)

        public string? DriverId { get; set; } // Optional: Driver being rated

        [Range(1, 5, ErrorMessage = "Please select a rating between 1 and 5")]
        public int Rating { get; set; } // 1 to 5 Stars

        [StringLength(500, ErrorMessage = "Comment cannot exceed 500 characters")]
        public string Comment { get; set; } = "";
    }
}