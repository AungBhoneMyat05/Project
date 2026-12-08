using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.ResponseCompression;
using RideNow.Components;
using RideNow.Data;
using RideNow.Domain;
using RideNow.Services;
using RideNow.Domain;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Components.Authorization;
using RideNow.Components.Account;

var builder = WebApplication.CreateBuilder(args);

// Add Antiforgery
builder.Services.AddAntiforgery();

// Add DbContextFactory
builder.Services.AddDbContextFactory<RideNowContext>(options =>
    options.UseSqlServer(builder.Configuration.GetConnectionString("RideNowContext") ??
        throw new InvalidOperationException("Connection string 'RideNowContext' not found.")));

builder.Services.AddQuickGridEntityFrameworkAdapter();
builder.Services.AddDatabaseDeveloperPageExceptionFilter();

// Add DbContext
builder.Services.AddDbContext<RideNowContext>(options =>
    options.UseSqlServer(builder.Configuration.GetConnectionString("RideNowContext")));

// ✅ FIXED: Add Identity services with RideNowUser
builder.Services.AddIdentity<RideNowUser, IdentityRole>(options =>
{
    options.SignIn.RequireConfirmedAccount = false;
    options.Password.RequireDigit = true;
    options.Password.RequireLowercase = true;
    options.Password.RequireUppercase = true;
    options.Password.RequireNonAlphanumeric = true;
    options.Password.RequiredLength = 8;
})
.AddEntityFrameworkStores<RideNowContext>()
.AddSignInManager()
.AddDefaultTokenProviders();

// Add Cascading Authentication State
builder.Services.AddCascadingAuthenticationState();

// Configure application cookie
builder.Services.ConfigureApplicationCookie(options =>
{
    options.LoginPath = "/login";
    options.LogoutPath = "/logout";
    options.AccessDeniedPath = "/access-denied";
});

// Add Razor Components
builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();

// Configure Antiforgery
builder.Services.AddAntiforgery(options =>
{
    options.SuppressXFrameOptionsHeader = true;
});

// Add HTTP Clients
builder.Services.AddHttpClient<SingaporeGeocodingService>();
builder.Services.AddHttpClient<LocationService>();

// ✅ FIXED: Add Identity-related services with RideNowUser
builder.Services.AddScoped<IdentityUserAccessor>();
builder.Services.AddScoped<IdentityRedirectManager>();
builder.Services.AddScoped<AuthenticationStateProvider, IdentityRevalidatingAuthenticationStateProvider>();
builder.Services.AddSingleton<IEmailSender<RideNowUser>, IdentityNoOpEmailSender>();

// SignalR configuration
builder.Services.AddSignalR(options =>
{
    options.ClientTimeoutInterval = TimeSpan.FromSeconds(120);
    options.HandshakeTimeout = TimeSpan.FromSeconds(30);
    options.KeepAliveInterval = TimeSpan.FromSeconds(30);
    options.MaximumReceiveMessageSize = null;
    options.EnableDetailedErrors = true;
});

Console.WriteLine("✅ SignalR configured with extended timeouts");

// Blazor Server configuration
builder.Services.AddServerSideBlazor(options =>
{
    options.DetailedErrors = true;
    options.DisconnectedCircuitRetentionPeriod = TimeSpan.FromMinutes(5);
    options.DisconnectedCircuitMaxRetained = 100;
    options.JSInteropDefaultCallTimeout = TimeSpan.FromMinutes(2);
});

Console.WriteLine("✅ Blazor Server configured with extended retention");

// Response Compression
builder.Services.AddResponseCompression(opts =>
{
    opts.MimeTypes = ResponseCompressionDefaults.MimeTypes.Concat(
        new[] { "application/octet-stream" });
    opts.EnableForHttps = true;
});

Console.WriteLine("✅ Response compression enabled");

// Real-time service
builder.Services.AddSingleton<RideStatusService>();

Console.WriteLine("✅ RideStatusService registered");

var app = builder.Build();

// USE Response Compression
app.UseResponseCompression();

Console.WriteLine("✅ Using response compression in pipeline");

// --- RUN SEEDER ---
//using (var scope = app.Services.CreateScope())
//{
//    var services = scope.ServiceProvider;

//    var context = services.GetRequiredService<RideNowContext>();
//    var userManager = services.GetRequiredService<UserManager<RideNowUser>>();  // ✅ FIXED
//    var roleManager = services.GetRequiredService<RoleManager<IdentityRole>>();

//    // Create roles first
//    var roles = new[] { "Admin", "Driver", "Customer" };
//    foreach (var role in roles)
//    {
//        if (!await roleManager.RoleExistsAsync(role))
//        {
//            await roleManager.CreateAsync(new IdentityRole(role));
//        }
//    }

//    // Run the seed scripts
//    await DbSeeder.SeedCars(context);
//    await DbSeeder.SeedUsers(userManager, roleManager);
//}
using (var scope = app.Services.CreateScope())
{
    var services = scope.ServiceProvider;
    try
    {
        var context = services.GetRequiredService<RideNowContext>();
        var userManager = services.GetRequiredService<UserManager<RideNowUser>>();
        var roleManager = services.GetRequiredService<RoleManager<IdentityRole>>();

        // ✅ UPDATED: Call the single Initialize method
        // This now handles DB Creation + Roles + Fleet + Users all at once
        await RideNow.Data.DbSeeder.Initialize(context, userManager, roleManager);
    }
    catch (Exception ex)
    {
        // It's good practice to log errors if seeding fails
        var logger = services.GetRequiredService<ILogger<Program>>();
        logger.LogError(ex, "An error occurred while seeding the database.");
    }
}

// Configure the HTTP request pipeline
if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error", createScopeForErrors: true);
    app.UseHsts();
}
else
{
    app.UseMigrationsEndPoint();
}

app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();

// Add authentication and authorization middleware
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

// Map Razor Components
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

// Map Additional Identity Endpoints
app.MapAdditionalIdentityEndpoints();

app.Run();