import Link from "next/link";
import "./globals.css";

export const metadata = {
  title: "MCP Control Plane",
  description: "Governance gateway for MCP tools",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="topbar">
          <Link href="/agents" className="brand">MCP Control Plane</Link>
          <nav>
            <Link href="/agents">Agents</Link>
            <Link href="/logs">Audit log</Link>
            <Link href="/usage">Usage</Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
