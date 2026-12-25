import BookingHelpChatbot from "../common/BookingHelpChatbot";
import Navbar from "./Navbar";

export default function AppLayout({ children }) {
  return (
    <div className="app-shell">
      <Navbar />
      <main className="main-container">{children}</main>
      <footer className="footer">
        TAG-VB — Trust-Aware Genetic Vendor Bundling Platform
      </footer>
      <BookingHelpChatbot />
    </div>
  );
}
