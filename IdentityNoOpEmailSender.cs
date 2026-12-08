//using Microsoft.AspNetCore.Identity;
//using Microsoft.AspNetCore.Identity.UI.Services;
//using RideNow.Domain;

//namespace RideNow.Components.Account
//{
//    // This is a no-op email sender that doesn't actually send emails
//    // Replace this with a real email sender in production
//    internal sealed class IdentityNoOpEmailSender : IEmailSender<User>
//    {
//        private readonly IEmailSender _emailSender = new NoOpEmailSender();

//        public Task SendConfirmationLinkAsync(User user, string email, string confirmationLink) =>
//            _emailSender.SendEmailAsync(email, "Confirm your email",
//                $"Please confirm your account by <a href='{confirmationLink}'>clicking here</a>.");

//        public Task SendPasswordResetLinkAsync(User user, string email, string resetLink) =>
//            _emailSender.SendEmailAsync(email, "Reset your password",
//                $"Please reset your password by <a href='{resetLink}'>clicking here</a>.");

//        public Task SendPasswordResetCodeAsync(User user, string email, string resetCode) =>
//            _emailSender.SendEmailAsync(email, "Reset your password",
//                $"Please reset your password using the following code: {resetCode}");
//    }

//    internal sealed class NoOpEmailSender : IEmailSender
//    {
//        public Task SendEmailAsync(string email, string subject, string htmlMessage)
//        {
//            // In development, just log the email instead of sending it
//            Console.WriteLine($"Email to: {email}");
//            Console.WriteLine($"Subject: {subject}");
//            Console.WriteLine($"Message: {htmlMessage}");
//            return Task.CompletedTask;
//        }
//    }
//}

using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Identity.UI.Services;
using RideNow.Domain;

namespace RideNow.Components.Account
{
    // This is a no-op email sender that doesn't actually send emails
    // Replace this with a real email sender in production
    internal sealed class IdentityNoOpEmailSender : IEmailSender<RideNowUser>
    {
        private readonly IEmailSender _emailSender = new NoOpEmailSender();

        public Task SendConfirmationLinkAsync(RideNowUser user, string email, string confirmationLink) =>
            _emailSender.SendEmailAsync(email, "Confirm your email",
                $"Please confirm your account by <a href='{confirmationLink}'>clicking here</a>.");

        public Task SendPasswordResetLinkAsync(RideNowUser user, string email, string resetLink) =>
            _emailSender.SendEmailAsync(email, "Reset your password",
                $"Please reset your password by <a href='{resetLink}'>clicking here</a>.");

        public Task SendPasswordResetCodeAsync(RideNowUser user, string email, string resetCode) =>
            _emailSender.SendEmailAsync(email, "Reset your password",
                $"Please reset your password using the following code: {resetCode}");
    }

    internal sealed class NoOpEmailSender : IEmailSender
    {
        public Task SendEmailAsync(string email, string subject, string htmlMessage)
        {
            // In development, just log the email instead of sending it
            Console.WriteLine($"Email to: {email}");
            Console.WriteLine($"Subject: {subject}");
            Console.WriteLine($"Message: {htmlMessage}");
            return Task.CompletedTask;
        }
    }
}