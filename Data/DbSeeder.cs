using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using RideNow.Domain;
using System.Text;

namespace RideNow.Data
{
    public static class DbSeeder
    {
        public static async Task Initialize(RideNowContext context, UserManager<RideNowUser> userManager, RoleManager<IdentityRole> roleManager)
        {
            context.Database.EnsureCreated();

            // 1. Seed Roles & Vehicle Types First
            await SeedRoles(roleManager);
            await SeedVehicleTypes(context);

            // 2. Seed Users & Fleet (This now includes your specific driver list)
            await SeedUsersAndFleet(context, userManager);

            // 3. Seed Rides & Payments (Earnings) - Only Completed Rides as requested
            await SeedRideRequestsAndPayments(context, userManager);
            //2.ADD THIS NEW LINE TO RUN THE FIX
            await FixIncorrectSeededData(context, userManager);
        }

        private static async Task SeedRoles(RoleManager<IdentityRole> roleManager)
        {
            string[] roles = { "Admin", "Driver", "Customer" };
            foreach (var role in roles)
            {
                if (!await roleManager.RoleExistsAsync(role))
                {
                    await roleManager.CreateAsync(new IdentityRole(role));
                }
            }
        }

        private static async Task SeedVehicleTypes(RideNowContext context)
        {
            if (context.VehicleType.Any()) return;

            var types = new List<VehicleType>
            {
                new VehicleType { Class = "Standard", CostPerKm = 1.00m, DateCreated = DateTime.Now },
                new VehicleType { Class = "Premium", CostPerKm = 2.00m, DateCreated = DateTime.Now },
                new VehicleType { Class = "Van", CostPerKm = 3.50m, DateCreated = DateTime.Now }
            };

            context.VehicleType.AddRange(types);
            await context.SaveChangesAsync();
        }

        private static async Task SeedUsersAndFleet(RideNowContext context, UserManager<RideNowUser> userManager)
        {
            // 1. Seed Admin
            if (await userManager.FindByEmailAsync("admin@ridenow.com") == null)
            {
                var admin = new RideNowUser { UserName = "admin@ridenow.com", Email = "admin@ridenow.com", FirstName = "Super", LastName = "Admin", Role = "Admin", EmailConfirmed = true };
                await userManager.CreateAsync(admin, "Admin@123");
                await userManager.AddToRoleAsync(admin, "Admin");
            }

            // 2. Seed Customer
            if (await userManager.FindByEmailAsync("customer@ridenow.com") == null)
            {
                var customer = new RideNowUser { UserName = "customer@ridenow.com", Email = "customer@ridenow.com", FirstName = "Jane", LastName = "Customer", Role = "Customer", EmailConfirmed = true };
                await userManager.CreateAsync(customer, "Customer@123");
                await userManager.AddToRoleAsync(customer, "Customer");
            }

            // 3. Seed Drivers based on your request
            // We define the list of drivers + their vehicle details here
            var driversToSeed = new List<(string Name, string Email, string License, string Status, string Make, string Model, string Type, int Seats, string Plate, DateTime DateCreated)>
            {
                ("John Tan", "driver_std1@ridenow.com", "DL123456789", "Available", "Toyota", "Prius", "Standard", 4, "SGA 1001 A", new DateTime(2023, 1, 15)),
                ("Ali Baba", "driver_std2@ridenow.com", "DL987654321", "Available", "Honda", "Civic", "Standard", 4, "SGB 5678 B", new DateTime(2023, 3, 10)),
                ("Elon Musk", "driver_prem1@ridenow.com", "DL456789123", "Busy", "Tesla", "Model 3", "Premium", 4, "SGC 9012 C", new DateTime(2023, 6, 20)),
                ("Big Mike", "driver_van1@ridenow.com", "DL789123456", "Available", "Ford", "Transit", "Van", 6, "SGD 3456 D", new DateTime(2023, 8, 5)),
                ("Ip Man", "driver_van2@ridenow.com", "DL321654987", "Available", "Nissan", "Leaf", "Van", 6, "SGE 7890 E", new DateTime(2023, 10, 12)),
                ("Lim Ah Boy", "driver_prem2@ridenow.com", "DL147258369", "Available", "Hyundai", "Ioniq 5", "Premium", 4, "SGF 1122 F", new DateTime(2023, 11, 25)),
                ("Tan Ah Kow", "driver_std3@ridenow.com", "DL963852741", "Offline", "Toyota", "Altis", "Standard", 4, "SGH 3344 G", new DateTime(2024, 1, 8)),
                ("Siti Binte", "driver_std4@ridenow.com", "DL852963147", "Available", "Honda", "Vezel", "Standard", 4, "SGJ 5566 H", new DateTime(2024, 2, 14)),
                ("Ravi Kumar", "driver_prem3@ridenow.com", "DL741852963", "Busy", "Mercedes", "C180", "Premium", 4, "SGK 7788 J", new DateTime(2024, 3, 20)),
                ("Xiao Ming", "driver_van3@ridenow.com", "DL159753486", "Available", "Toyota", "HiAce", "Van", 6, "SGL 9900 K", new DateTime(2024, 4, 18))
            };

            // Get Type IDs from DB
            var stdId = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Standard"))?.Id ?? 1;
            var premId = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Premium"))?.Id ?? 1;
            var vanId = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Van"))?.Id ?? 1;

            foreach (var item in driversToSeed)
            {
                if (await userManager.FindByEmailAsync(item.Email) == null)
                {
                    // A. Create Identity User
                    var user = new RideNowUser
                    {
                        UserName = item.Email,
                        Email = item.Email,
                        FirstName = item.Name.Split(' ')[0],
                        LastName = item.Name.Split(' ').Length > 1 ? item.Name.Split(' ')[1] : "",
                        EmailConfirmed = true,
                        Role = "Driver",
                        DateCreated = item.DateCreated,
                        // Denormalized fields for quick access (optional depending on your model)
                        VehicleType = item.Type,
                        VehicleModel = $"{item.Make} {item.Model}",
                        SeatCapacity = item.Seats
                    };

                    var result = await userManager.CreateAsync(user, "Driver@123");

                    if (result.Succeeded)
                    {
                        await userManager.AddToRoleAsync(user, "Driver");

                        // B. Create Driver Details
                        var driverDetail = new DriverDetails
                        {
                            UserId = user.Id,
                            DriverStatus = item.Status, // Uses "Available", "Busy", "Offline" from list
                            LicenseNumber = item.License,
                            DateCreated = item.DateCreated,
                            DateUpdated = DateTime.Now
                        };
                        context.DriverDetails.Add(driverDetail);
                        await context.SaveChangesAsync();

                        // C. Create Vehicle
                        int typeId = item.Type == "Van" ? vanId : (item.Type == "Premium" ? premId : stdId);

                        var vehicle = new Vehicle
                        {
                            Make = item.Make,
                            Model = item.Model,
                            Color = "White", // Defaulting color since it wasn't in the requested list
                            Year = 2023,
                            Capacity = item.Seats,
                            LicensePlateNumber = item.Plate,
                            RentalPrice = 0,
                            VehicleStatus = "Active",
                            VehicleTypeId = typeId,
                            DateCreated = item.DateCreated,
                            DriverId = driverDetail.Id
                        };
                        context.Vehicles.Add(vehicle);
                        await context.SaveChangesAsync();

                        // D. Link Driver back to Vehicle
                        driverDetail.VehicleId = vehicle.Id;
                        context.DriverDetails.Update(driverDetail);
                        await context.SaveChangesAsync();
                    }
                }
            }
        }
        // 🟢 3. ADD THIS NEW METHOD AT THE BOTTOM OF THE CLASS
        private static async Task FixIncorrectSeededData(RideNowContext context, UserManager<RideNowUser> userManager)
        {
            // Get the correct ID for "Van" type
            var vanType = await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Van");
            if (vanType == null) return;

            // List of drivers that need fixing
            var driversToFix = new[] { "driver_van2@ridenow.com", "driver_van3@ridenow.com" };

            foreach (var email in driversToFix)
            {
                var user = await userManager.FindByEmailAsync(email);
                if (user != null)
                {
                    // Find the driver details
                    var driverDetail = await context.DriverDetails
                        .Include(d => d.Vehicle)
                        .FirstOrDefaultAsync(d => d.UserId == user.Id);

                    // If they have a vehicle, force update it
                    if (driverDetail != null && driverDetail.Vehicle != null)
                    {
                        bool needsUpdate = false;

                        // Check 1: Fix Capacity
                        if (driverDetail.Vehicle.Capacity != 6)
                        {
                            driverDetail.Vehicle.Capacity = 6;
                            needsUpdate = true;
                        }

                        // Check 2: Fix Vehicle Type
                        if (driverDetail.Vehicle.VehicleTypeId != vanType.Id)
                        {
                            driverDetail.Vehicle.VehicleTypeId = vanType.Id;
                            needsUpdate = true;
                        }

                        // Check 3: Fix Denormalized Data on User Table (if you use it)
                        if (user.SeatCapacity != 6 || user.VehicleType != "Van")
                        {
                            user.SeatCapacity = 6;
                            user.VehicleType = "Van";
                            await userManager.UpdateAsync(user);
                        }

                        if (needsUpdate)
                        {
                            context.Vehicles.Update(driverDetail.Vehicle);
                            Console.WriteLine($"✅ Fixed vehicle data for {email}");
                        }
                    }
                }
            }

            await context.SaveChangesAsync();
        }
        // 🟢 SEED COMPLETED RIDES & PAYMENTS (EARNINGS)
        private static async Task SeedRideRequestsAndPayments(RideNowContext context, UserManager<RideNowUser> userManager)
        {
            if (context.Payments.Any()) return;

            // 1. Get Actors
            var customer = await userManager.FindByEmailAsync("customer@ridenow.com");
            var driverStd = await userManager.FindByEmailAsync("driver_std1@ridenow.com");   // John Tan
            var driverPrem = await userManager.FindByEmailAsync("driver_prem1@ridenow.com"); // Elon Musk
            var driverVan = await userManager.FindByEmailAsync("driver_van1@ridenow.com");   // Big Mike

            if (customer == null || driverStd == null) return;

            // 2. Get Pricing Rates
            var stdRate = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Standard"))?.CostPerKm ?? 1.00m;
            var premRate = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Premium"))?.CostPerKm ?? 2.00m;
            var vanRate = (await context.VehicleType.FirstOrDefaultAsync(v => v.Class == "Van"))?.CostPerKm ?? 3.50m;
            decimal baseFare = 5.00m;

            // 3. Define Completed Ride Scenarios
            var rides = new List<RideRequest>
            {
                // Ride 1: John Tan (Standard)
                new RideRequest
                {
                    CustomerId = customer.Id,
                    DriverId = driverStd.Id,
                    PickupLocation = "Changi Airport T3",
                    DropoffLocation = "Marina Bay Sands",
                    RequestedCarType = "Standard",
                    Price = baseFare + (10 * stdRate),
                    Status = "Completed",
                    RequestTime = DateTime.Now.AddDays(-2).AddHours(-4)
                },

                // Ride 2: Elon Musk (Premium)
                new RideRequest
                {
                    CustomerId = customer.Id,
                    DriverId = driverPrem?.Id,
                    PickupLocation = "Orchard Road",
                    DropoffLocation = "Sentosa Cove",
                    RequestedCarType = "Premium",
                    Price = baseFare + (15 * premRate),
                    Status = "Completed",
                    RequestTime = DateTime.Now.AddDays(-1).AddHours(-2)
                },

                // Ride 3: Big Mike (Van)
                new RideRequest
                {
                    CustomerId = customer.Id,
                    DriverId = driverVan?.Id,
                    PickupLocation = "VivoCity",
                    DropoffLocation = "Jurong East",
                    RequestedCarType = "Van",
                    Price = baseFare + (8 * vanRate),
                    Status = "Completed",
                    RequestTime = DateTime.Now.AddHours(-5)
                }
            };

            context.RideRequests.AddRange(rides);
            await context.SaveChangesAsync();

            // 4. Create Payments
            var payments = new List<Payment>();

            foreach (var ride in rides)
            {
                if (ride.Status == "Completed")
                {
                    payments.Add(new Payment
                    {
                        BookingId = ride.Id,
                        Amount = ride.Price,
                        PaymentMethod = "CreditCard",
                        PaymentStatus = "Completed",
                        PaymentTime = ride.RequestTime.AddMinutes(30),
                        TransactionReference = $"TXN-{DateTime.Now.Ticks}-{ride.Id}",
                        Discount = 0
                    });
                }
            }

            context.Payments.AddRange(payments);
            await context.SaveChangesAsync();
        }
    }
}