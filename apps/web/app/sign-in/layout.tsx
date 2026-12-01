import type { Metadata } from "next";
import "./sign-in.css";

export const metadata: Metadata = {
  title: "Sign in | DataNexus AI Enterprise",
  description: "Access the DataNexus workspace for eight data domains, Power BI reporting, AI and governance.",
};

export default function SignInLayout({ children }: { children: React.ReactNode }) {
  return children;
}
