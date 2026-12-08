using RideNow.Data;
using Microsoft.AspNetCore.Identity;
using RideNow.Domain;
namespace RideNow.Components.Account
{
    internal sealed class IdentityUserAccessor(UserManager<RideNowUser> userManager, IdentityRedirectManager redirectManager)
    {
        public async Task<RideNowUser> GetRequiredUserAsync(HttpContext context)
        {
            var user = await userManager.GetUserAsync(context.User);

            if (user is null)
            {
                redirectManager.RedirectToWithStatus("Account/InvalidUser", $"Error: Unable to load user with ID '{userManager.GetUserId(context.User)}'.", context);
            }

            return user;
        }
    }
}
