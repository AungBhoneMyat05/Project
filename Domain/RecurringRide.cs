using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace RideNow.Domain
{
    public class RecurringRide
    {
        public int Id { get; set; }
        public string? AssignedDriverId { get; set; }
        public string? CustomerId { get; set; }
        public string? PlanName { get; set; } = "Custom";
        public string? PickupLocation { get; set; }
        public string? DropoffLocation { get; set; }
        public string Frequency { get; set; } = "Daily";
        public DateTime StartDate { get; set; } = DateTime.Now;
        public DateTime EndDate { get; set; } = DateTime.Now.AddMonths(1);
        public TimeSpan PreferredTime { get; set; } = new TimeSpan(8, 0, 0);
        public string ScheduleState { get; set; } = "Active";
        public string RequestedCarType { get; set; } = "Standard";

        // --- 🆕 NEW FIELDS FOR PRICING ---
        [Column(TypeName = "decimal(18,2)")]
        public decimal PricePerTrip { get; set; } = 15.00m; // Default $15 SGD

        // Helper to show estimated monthly cost (Not stored in DB)
        public decimal EstimatedMonthly => PricePerTrip * (Frequency == "Daily" ? 30 : 20);
    }
}