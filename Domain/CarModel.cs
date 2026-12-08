using System.ComponentModel.DataAnnotations;

namespace RideNow.Domain
{
    public class CarModel
    {
        public int Id { get; set; }

        [Required]
        public string Make { get; set; } = ""; // e.g. "Toyota"

        [Required]
        public string Model { get; set; } = ""; // e.g. "Prius"

        [Required]
        public string LicensePlate { get; set; } = ""; // e.g. "SGA 1234 A"

        [Range(2000, 2100)]
        public int Year { get; set; } = DateTime.Now.Year; // <--- Added back

        [Range(1, 50)]
        public int SeatCount { get; set; } = 4; // <--- Renamed back from 'Capacity'

        [Range(0, 1000)]
        public decimal BasePrice { get; set; } = 5.00m;

        public string Color { get; set; } = "White";

        // Helper to show a nice summary in dropdowns
        public string DisplayName => $"{Year} {Make} {Model} ({SeatCount} seats)";
    }
}