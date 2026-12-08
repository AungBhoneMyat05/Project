using System.Net.Http.Json;
using System.Text.Json.Serialization;

namespace RideNow.Services
{
    public class SingaporeGeocodingService
    {
        private readonly HttpClient _httpClient;

        public SingaporeGeocodingService(HttpClient httpClient)
        {
            _httpClient = httpClient;
        }

        // Get address and coordinates from Singapore postal code
        public async Task<PostalCodeResult?> GetLocationFromPostalCodeAsync(string postalCode)
        {
            try
            {
                // Clean postal code (remove spaces, dashes)
                postalCode = postalCode.Replace(" ", "").Replace("-", "");

                if (postalCode.Length != 6 || !int.TryParse(postalCode, out _))
                {
                    return null;
                }

                // Using OneMap API (Singapore Government's official mapping service)
                var url = $"https://www.onemap.gov.sg/api/common/elastic/search?searchVal={postalCode}&returnGeom=Y&getAddrDetails=Y";

                var response = await _httpClient.GetFromJsonAsync<OneMapResponse>(url);

                if (response?.Results != null && response.Results.Any())
                {
                    var result = response.Results.First();
                    return new PostalCodeResult
                    {
                        PostalCode = result.PostalCode ?? postalCode,
                        Address = result.Address,
                        Latitude = decimal.Parse(result.Latitude),
                        Longitude = decimal.Parse(result.Longitude),
                        BuildingName = result.BuildingName
                    };
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Postal code lookup error: {ex.Message}");
            }

            return null;
        }

        // Search for addresses (optional - for autocomplete)
        public async Task<List<PostalCodeResult>> SearchAddressAsync(string query)
        {
            try
            {
                var url = $"https://www.onemap.gov.sg/api/common/elastic/search?searchVal={Uri.EscapeDataString(query)}&returnGeom=Y&getAddrDetails=Y&pageNum=1";

                var response = await _httpClient.GetFromJsonAsync<OneMapResponse>(url);

                if (response?.Results != null)
                {
                    return response.Results.Select(r => new PostalCodeResult
                    {
                        PostalCode = r.PostalCode ?? "",
                        Address = r.Address,
                        Latitude = decimal.Parse(r.Latitude),
                        Longitude = decimal.Parse(r.Longitude),
                        BuildingName = r.BuildingName
                    }).ToList();
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Address search error: {ex.Message}");
            }

            return new List<PostalCodeResult>();
        }
    }

    public class PostalCodeResult
    {
        public string PostalCode { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string? BuildingName { get; set; }
        public decimal Latitude { get; set; }
        public decimal Longitude { get; set; }
    }

    public class OneMapResponse
    {
        [JsonPropertyName("found")]
        public int Found { get; set; }

        [JsonPropertyName("totalNumPages")]
        public int TotalNumPages { get; set; }

        [JsonPropertyName("pageNum")]
        public int PageNum { get; set; }

        [JsonPropertyName("results")]
        public List<OneMapResult> Results { get; set; } = new();
    }

    public class OneMapResult
    {
        [JsonPropertyName("SEARCHVAL")]
        public string SearchVal { get; set; } = string.Empty;

        [JsonPropertyName("BLK_NO")]
        public string? BlockNo { get; set; }

        [JsonPropertyName("ROAD_NAME")]
        public string? RoadName { get; set; }

        [JsonPropertyName("BUILDING")]
        public string? BuildingName { get; set; }

        [JsonPropertyName("ADDRESS")]
        public string Address { get; set; } = string.Empty;

        [JsonPropertyName("POSTAL")]
        public string? PostalCode { get; set; }

        [JsonPropertyName("LATITUDE")]
        public string Latitude { get; set; } = string.Empty;

        [JsonPropertyName("LONGITUDE")]
        public string Longitude { get; set; } = string.Empty;
    }
}