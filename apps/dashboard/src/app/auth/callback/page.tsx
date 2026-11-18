"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { completeOidcPkceCallback } from "@/lib/auth";
import { useDashboardStore } from "@/lib/store";
import { ErrorBanner, LoadingState } from "@/components/ui";

function OidcCallbackContent() {
  const params = useSearchParams();
  const router = useRouter();
  const setAccessToken = useDashboardStore((s) => s.setAccessToken);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const code = params.get("code");
    if (!code) {
      setError("Missing authorization code in OIDC callback.");
      return;
    }
    completeOidcPkceCallback(code)
      .then((token) => {
        setAccessToken(token);
        router.replace("/");
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [params, router, setAccessToken]);

  if (error) return <ErrorBanner error={error} />;
  return <LoadingState message="Completing OIDC PKCE sign-in..." />;
}

export default function OidcCallbackPage() {
  return (
    <Suspense fallback={<LoadingState message="Completing OIDC PKCE sign-in..." />}>
      <OidcCallbackContent />
    </Suspense>
  );
}
