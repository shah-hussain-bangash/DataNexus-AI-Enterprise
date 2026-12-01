import type { Metadata } from "next";
import "./sign-in.css";

export const metadata: Metadata = {
  title: "Sign in | DataNexus AI Enterprise",
  description: "Sign in to DataNexus AI Enterprise, a workspace for big data, Power BI reporting, generative AI and agentic AI.",
};

export default function SignInLayout({ children }: { children: React.ReactNode }) {
  return children;
}
