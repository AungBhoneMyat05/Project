namespace RideNow.Domain
{
    public class VehicleType : BaseDomainModel
    {
        public string? Class { get; set; }
        public string? BaseFare { get; set; }
        public decimal CostPerKm { get; set; }


    }
}
