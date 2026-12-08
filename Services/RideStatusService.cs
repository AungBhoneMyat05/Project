using System;
using System.Collections.Concurrent;
using System.Threading.Tasks;

namespace RideNow.Services
{
    /// <summary>
    /// Real-time service for ride status updates.
    /// This ensures customer UI updates when driver accepts/completes rides.
    /// </summary>
    public class RideStatusService
    {
        // Dictionary to track callbacks for each ride request
        private readonly ConcurrentDictionary<int, List<Func<Task>>> _callbacks = new();

        /// <summary>
        /// Subscribe to ride status changes.
        /// Call this from customer pages that need to be notified when ride status changes.
        /// </summary>
        /// <param name="rideRequestId">The ID of the ride request to monitor</param>
        /// <param name="callback">Function to call when status changes</param>
        public void SubscribeToRideUpdates(int rideRequestId, Func<Task> callback)
        {
            if (!_callbacks.ContainsKey(rideRequestId))
            {
                _callbacks[rideRequestId] = new List<Func<Task>>();
            }

            _callbacks[rideRequestId].Add(callback);
            Console.WriteLine($"RideStatusService: Subscribed to updates for ride #{rideRequestId}");
        }

        /// <summary>
        /// Unsubscribe from ride status changes.
        /// Call this when disposing components to prevent memory leaks.
        /// </summary>
        /// <param name="rideRequestId">The ID of the ride request</param>
        /// <param name="callback">The callback to remove</param>
        public void UnsubscribeFromRideUpdates(int rideRequestId, Func<Task> callback)
        {
            if (_callbacks.ContainsKey(rideRequestId))
            {
                _callbacks[rideRequestId].Remove(callback);

                // Clean up if no more subscribers
                if (_callbacks[rideRequestId].Count == 0)
                {
                    _callbacks.TryRemove(rideRequestId, out _);
                    Console.WriteLine($"RideStatusService: All subscribers removed for ride #{rideRequestId}");
                }
            }
        }

        /// <summary>
        /// Notify all subscribers when ride status changes.
        /// ⭐ CALL THIS METHOD when driver accepts, starts, or completes a ride.
        /// </summary>
        /// <param name="rideRequestId">The ID of the ride request that changed</param>
        public async Task NotifyRideStatusChanged(int rideRequestId)
        {
            Console.WriteLine($"RideStatusService: Notifying subscribers for ride #{rideRequestId}");

            if (_callbacks.ContainsKey(rideRequestId))
            {
                var callbacks = _callbacks[rideRequestId].ToList();
                Console.WriteLine($"RideStatusService: Found {callbacks.Count} subscriber(s)");

                foreach (var callback in callbacks)
                {
                    try
                    {
                        await callback.Invoke();
                        Console.WriteLine($"RideStatusService: Successfully notified a subscriber");
                    }
                    catch (Exception ex)
                    {
                        Console.WriteLine($"RideStatusService ERROR: Failed to notify subscriber - {ex.Message}");
                    }
                }
            }
            else
            {
                Console.WriteLine($"RideStatusService: No subscribers found for ride #{rideRequestId}");
            }
        }

        /// <summary>
        /// Clear all subscriptions (useful for cleanup).
        /// </summary>
        public void ClearAllSubscriptions()
        {
            var count = _callbacks.Count;
            _callbacks.Clear();
            Console.WriteLine($"RideStatusService: Cleared all subscriptions ({count} ride requests)");
        }

        /// <summary>
        /// Get the number of active subscriptions for debugging.
        /// </summary>
        public int GetActiveSubscriptionCount()
        {
            return _callbacks.Count;
        }

        /// <summary>
        /// Get the number of subscribers for a specific ride.
        /// </summary>
        public int GetSubscriberCount(int rideRequestId)
        {
            if (_callbacks.ContainsKey(rideRequestId))
            {
                return _callbacks[rideRequestId].Count;
            }
            return 0;
        }
    }
}
