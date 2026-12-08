using Microsoft.AspNetCore.Identity.EntityFrameworkCore;  // THIS LINE IS CRITICAL
using Microsoft.EntityFrameworkCore;
using RideNow.Configurations.Entities;
using RideNow.Domain;
using System.Reflection.Emit;

namespace RideNow.Data
{
    public class RideNowContext : IdentityDbContext<RideNowUser>  
    {
        public RideNowContext(DbContextOptions<RideNowContext> options)
            : base(options)
        {
        }
        public DbSet<UserPreference> UserPreferences { get; set; }
        public DbSet<RideNow.Domain.DriverDetails> DriverDetails { get; set; } = default!;
        public DbSet<RideNow.Domain.Vehicle> Vehicles { get; set; } = default!;
        public DbSet<RideNow.Domain.VehicleType> VehicleType { get; set; } = default!;
        public DbSet<RideRequest> RideRequests { get; set; }
        public DbSet<CarModel> CarModels { get; set; }
        public DbSet<Payment> Payments { get; set; } = null!;
        public DbSet<Voucher> Vouchers { get; set; } = null!;
        public DbSet<VoucherUsage> VoucherUsage { get; set; } = null!;
        public DbSet<Review> Reviews { get; set; }
        public DbSet<RecurringRide> RecurringRides { get; set; }
        protected override void OnModelCreating(ModelBuilder builder)
        {
            base.OnModelCreating(builder);
            builder.ApplyConfiguration(new RoleSeed());
            builder.ApplyConfiguration(new UserSeed());
            builder.ApplyConfiguration(new VoucherSeed());
            builder.ApplyConfiguration(new UserRoleSeed());
        }
    }
}