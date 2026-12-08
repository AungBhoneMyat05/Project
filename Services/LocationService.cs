using System.Net.Http;
using System.Text;
using System.Text.Json;
using Newtonsoft.Json.Linq;

namespace RideNow.Services
{
    /// <summary>
    /// Service responsible for handling location-based operations such as Geocoding, 
    /// Route Calculation, and Address Autocomplete using the OpenRouteService API.
    /// </summary>
    public class LocationService
    {
        // 1. Dependency Injection Fields
        // _httpClient: Used to make HTTP requests to the external API.
        // _apiKey: Stores the API key retrieved from configuration.
        private readonly HttpClient _httpClient;
        private readonly string _apiKey;

        // 2. Constructor
        // Initializes the service by injecting the HttpClient and retrieving the API key from appsettings.
        public LocationService(HttpClient httpClient, IConfiguration configuration)
        {
            _httpClient = httpClient;
            // Retreives the API key; throws an exception if the key is missing to prevent runtime failures later.
            _apiKey = configuration["OpenRouteService:ApiKey"] ?? throw new Exception("API Key not found");
        }

        /// <summary>
        /// Converts a text address into geospatial coordinates (Latitude/Longitude).
        /// </summary>
        /// <param name="address">The address string to geocode.</param>
        /// <returns>A LocationCoordinates object or null if not found.</returns>
        public async Task<LocationCoordinates?> GeocodeAddressAsync(string address)
        {
            try
            {
                // Construct the API URL for the Geocoding Search endpoint
                var url = $"https://api.openrouteservice.org/geocode/search?api_key={_apiKey}&text={Uri.EscapeDataString(address)}";

                // Execute the HTTP GET request
                var response = await _httpClient.GetAsync(url);
                response.EnsureSuccessStatusCode();

                // Parse the JSON response using Newtonsoft.Json (JObject)
                var content = await response.Content.ReadAsStringAsync();
                var json = JObject.Parse(content);

                // Validate if any features (results) were returned
                var features = json["features"];
                if (features == null || !features.Any())
                {
                    return null;
                }

                // Extract data from the first result (most relevant match)
                var firstFeature = features[0];
                var coordinates = firstFeature["geometry"]?["coordinates"];
                var properties = firstFeature["properties"];

                // Validate coordinate data integrity
                if (coordinates == null || coordinates.Count() < 2)
                {
                    return null;
                }

                // Map the JSON result to the domain model
                // Note: OpenRouteService returns [Longitude, Latitude] order
                return new LocationCoordinates
                {
                    Longitude = coordinates[0]?.Value<double>() ?? 0,
                    Latitude = coordinates[1]?.Value<double>() ?? 0,
                    FormattedAddress = properties?["label"]?.ToString() ?? address
                };
            }
            catch (Exception ex)
            {
                // Error handling: Log to console and return null to prevent app crash
                Console.WriteLine($"Geocoding error: {ex.Message}");
                return null;
            }
        }

        /// <summary>
        /// Calculates the driving distance and duration between two points.
        /// </summary>
        /// <param name="pickup">Start coordinates.</param>
        /// <param name="dropoff">End coordinates.</param>
        /// <returns>RouteResult containing distance (km) and duration (mins).</returns>
        public async Task<RouteResult?> CalculateRouteAsync(LocationCoordinates pickup, LocationCoordinates dropoff)
        {
            try
            {
                // Construct the API URL for the Directions endpoint
                var url = $"https://api.openrouteservice.org/v2/directions/driving-car?api_key={_apiKey}";

                // Create the JSON payload for the POST request
                // Contains the start and end coordinates
                var requestBody = new
                {
                    coordinates = new[]
                    {
                        new[] { pickup.Longitude, pickup.Latitude },
                        new[] { dropoff.Longitude, dropoff.Latitude }
                    }
                };

                // Serialize payload and set content type headers
                var jsonContent = JsonSerializer.Serialize(requestBody);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                // Execute the HTTP POST request
                var response = await _httpClient.PostAsync(url, content);
                response.EnsureSuccessStatusCode();

                // Parse the response
                var responseContent = await response.Content.ReadAsStringAsync();
                var json = JObject.Parse(responseContent);

                // Check for valid route data
                var routes = json["routes"];
                if (routes == null || !routes.Any())
                {
                    return null;
                }

                // Extract summary statistics from the first route found
                var firstRoute = routes[0];
                var summary = firstRoute["summary"];

                if (summary == null)
                {
                    return null;
                }

                // Map results and perform unit conversions:
                // Distance: Meters -> Kilometers
                // Duration: Seconds -> Minutes
                return new RouteResult
                {
                    DistanceKm = summary["distance"]?.Value<double>() / 1000.0 ?? 0,
                    DurationMinutes = summary["duration"]?.Value<double>() / 60.0 ?? 0
                };
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Route calculation error: {ex.Message}");
                return null;
            }
        }

        /// <summary>
        /// Provides autocomplete suggestions for address inputs.
        /// </summary>
        /// <param name="query">The partial address typed by the user.</param>
        /// <returns>A list of address suggestions.</returns>
        public async Task<List<AddressSuggestion>> SearchAddressesAsync(string query)
        {
            try
            {
                // Construct URL for Autocomplete endpoint
                // Note: 'boundary.country=SG' restricts results to Singapore
                var url = $"https://api.openrouteservice.org/geocode/autocomplete?api_key={_apiKey}&text={Uri.EscapeDataString(query)}&boundary.country=SG&size=5";

                // Execute HTTP GET
                var response = await _httpClient.GetAsync(url);
                response.EnsureSuccessStatusCode();

                // Parse JSON response
                var content = await response.Content.ReadAsStringAsync();
                var json = JObject.Parse(content);

                var features = json["features"];
                if (features == null || !features.Any())
                {
                    return new List<AddressSuggestion>();
                }

                // Loop through results and map them to AddressSuggestion objects
                var suggestions = new List<AddressSuggestion>();
                foreach (var feature in features.Take(5))
                {
                    var coords = feature["geometry"]?["coordinates"];
                    var props = feature["properties"];

                    if (coords != null && coords.Count() >= 2 && props != null)
                    {
                        suggestions.Add(new AddressSuggestion
                        {
                            Label = props["label"]?.ToString() ?? query,
                            Lng = coords[0]?.Value<double>() ?? 0,
                            Lat = coords[1]?.Value<double>() ?? 0
                        });
                    }
                }

                return suggestions;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Autocomplete error: {ex.Message}");
                return new List<AddressSuggestion>();
            }
        }

        /// <summary>
        /// Calculates the ride fare based on distance, duration, and vehicle type multiplier.
        /// </summary>
        public decimal CalculateFare(double distanceKm, double durationMinutes, string carType)
        {
            // Base pricing constants
            var baseFare = 3.00m;
            var perKm = 0.80m;
            var perMinute = 0.15m;
            var minimumFare = 5.00m;

            // Determine price multiplier based on selected vehicle type
            var multiplier = carType switch
            {
                "Premium" => 1.8m,
                "Van" => 2.2m,
                _ => 1.0m // Standard
            };

            // Formula: (Base + (Dist * Rate) + (Time * Rate)) * Multiplier
            var fare = (baseFare + (decimal)distanceKm * perKm + (decimal)durationMinutes * perMinute) * multiplier;

            // Ensure fare does not drop below minimum threshold
            fare = Math.Max(fare, minimumFare * multiplier);

            // Return rounded to 2 decimal places for currency
            return Math.Round(fare, 2);
        }
    }

    // --- HELPER DTO CLASSES ---

    public class LocationCoordinates
    {
        public double Latitude { get; set; }
        public double Longitude { get; set; }
        public string FormattedAddress { get; set; } = string.Empty;
    }

    public class RouteResult
    {
        public double DistanceKm { get; set; }
        public double DurationMinutes { get; set; }
    }

    public class AddressSuggestion
    {
        public string Label { get; set; } = "";
        public double Lat { get; set; }
        public double Lng { get; set; }
    }
}