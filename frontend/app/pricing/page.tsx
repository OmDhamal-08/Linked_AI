"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Check } from "lucide-react";
import { PublicHeader } from "@/components/layout/public-header";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { useAuth } from "@/hooks/use-auth";
import { usePlans } from "@/hooks/use-taxonomy";
import { apiFetch, errorMessage } from "@/lib/api";
import { MOCK_PAYMENTS_ENABLED } from "@/lib/config";
import type { SubscriptionInfo } from "@/types/api";

function Feature({ included, children }: { included: boolean; children: React.ReactNode }) {
  return (
    <li className={`flex items-start gap-2 text-sm ${included ? "text-ink-800" : "text-ink-400"}`}>
      <Check className={`mt-0.5 h-4 w-4 shrink-0 ${included ? "text-brand-600" : "text-ink-300"}`} aria-hidden="true" />
      <span>
        {children}
        {!included ? <span className="sr-only"> (not included)</span> : null}
      </span>
    </li>
  );
}

export default function PricingPage() {
  const plans = usePlans();
  const { user, refresh } = useAuth();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<{ tone: "success" | "danger"; message: string } | null>(null);

  async function activatePremium() {
    setBusy(true);
    setStatus(null);
    try {
      await apiFetch<SubscriptionInfo>("/subscription/mock-upgrade", { method: "POST" });
      await refresh();
      setStatus({ tone: "success", message: "Premium plan is now active!" });
    } catch (err) {
      setStatus({ tone: "danger", message: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-white">
      <PublicHeader />
      <main id="main" className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="text-center">
          <h1 className="text-3xl font-semibold text-ink-900">Simple plans</h1>
          <p className="mt-3 text-ink-600">Start free. Upgrade when you want full posts and the complete enhanced version.</p>
        </div>

        {!plans ? (
          <div className="mt-10">
            <Alert>Loading plan details…</Alert>
          </div>
        ) : null}

        {status ? (
          <div className="mt-6">
            <Alert tone={status.tone === "success" ? "success" : "danger"}>{status.message}</Alert>
          </div>
        ) : null}

        <div className="mt-12 grid gap-6 md:grid-cols-2">
          <section aria-labelledby="free-plan" className="flex flex-col rounded-md border border-ink-200 bg-white p-8">
            <div className="flex items-baseline justify-between">
              <h2 id="free-plan" className="text-lg font-semibold text-ink-900">
                Free
              </h2>
              <span className="text-2xl font-bold text-ink-900">
                {plans?.free.price_label ?? "$0"}
                <span className="text-sm font-normal text-ink-500"> / mo</span>
              </span>
            </div>
            <p className="mt-1 text-sm text-ink-500">For trying it out and improving your drafts.</p>
            <ul className="mt-6 flex flex-1 flex-col gap-3">
              <Feature included>
                {plans ? plans.free.generations_per_day : 3} post blueprints per day (max {plans ? plans.free.monthly_cap : 25} / month)
              </Feature>
              <Feature included>{plans ? plans.free.enhancements_per_day : 3} draft analyses per day</Feature>
              <Feature included>Blueprint only (hooks, structure, keywords)</Feature>
              <Feature included={Boolean(plans?.free.full_post_generation)}>Complete generated posts</Feature>
              <Feature included={Boolean(plans?.free.enhanced_post)}>Complete enhanced posts</Feature>
              <Feature included={false}>Multiple variations and advanced review</Feature>
            </ul>
            {user ? (
              <Link href="/dashboard" className="mt-8">
                <Button variant="secondary" className="w-full">
                  {user.plan === "free" ? "Current plan" : "Go to dashboard"}
                </Button>
              </Link>
            ) : (
              <Link href="/signup" className="mt-8">
                <Button variant="secondary" className="w-full">
                  Start free
                </Button>
              </Link>
            )}
          </section>

          <section aria-labelledby="premium-plan" className="flex flex-col rounded-md border border-ink-900 bg-white p-8">
            <div className="flex items-baseline justify-between">
              <h2 id="premium-plan" className="text-lg font-semibold text-ink-900">
                Premium
              </h2>
              <span className="text-2xl font-bold text-ink-900">
                {plans?.premium.price_label ?? "$9.99"}
                <span className="text-sm font-normal text-ink-500"> / mo</span>
              </span>
            </div>
            <p className="mt-1 text-sm text-ink-500">For people who publish regularly.</p>
            <ul className="mt-6 flex flex-1 flex-col gap-3">
              <Feature included>
                Up to {plans ? plans.premium.daily_cap : 25} posts per day (max {plans ? plans.premium.monthly_cap : 100} / month)
              </Feature>
              <Feature included>Complete generated posts</Feature>
              <Feature included>Complete enhanced posts</Feature>
              <Feature included>
                Up to {plans ? plans.premium.variations : 3} variations per request
              </Feature>
              <Feature included>Advanced editorial review</Feature>
            </ul>
            <div className="mt-8">
              {!user ? (
                <Link href="/signup">
                  <Button className="w-full">Get Premium</Button>
                </Link>
              ) : user.plan === "premium" ? (
                <Button variant="secondary" className="w-full" onClick={() => router.push("/settings")}>
                  Active — Manage in Settings
                </Button>
              ) : MOCK_PAYMENTS_ENABLED ? (
                <Button className="w-full" onClick={activatePremium} loading={busy}>
                  Activate Premium (test mode)
                </Button>
              ) : (
                <Link href="/settings">
                  <Button className="w-full">Manage in Settings</Button>
                </Link>
              )}
            </div>
          </section>
        </div>
        <p className="mt-8 text-center text-xs text-ink-500">
          Quality scores are guidance on clarity and structure. They do not predict LinkedIn reach.
        </p>
      </main>
    </div>
  );
}