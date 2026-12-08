using System;
using System.ComponentModel.DataAnnotations;

namespace RideNow.Domain
{
    public class UserPreference
    {
        public int Id { get; set; }

        [Required]
        public string UserId { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string PreferenceType { get; set; } = ""; // "Shortcut" or "RecentSearch"

        [Required]
        [MaxLength(100)]
        public string PreferenceKey { get; set; } = ""; // "Work", "Home", etc.

        [MaxLength(500)]
        public string PreferenceValue { get; set; } = ""; // The actual address string

        public DateTime DateCreated { get; set; } = DateTime.Now;
        public DateTime DateModified { get; set; } = DateTime.Now;
    }
}