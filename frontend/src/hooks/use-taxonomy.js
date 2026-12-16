import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

let cachedTaxonomy = null;
let cachedPlans = null;

export function useTaxonomy() {
  const [taxonomy, setTaxonomy] = useState(cachedTaxonomy);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (cachedTaxonomy) return;
    let active = true;
    apiFetch("/meta/taxonomy", { auth: false })
      .then((data) => {
        cachedTaxonomy = data;
        if (active) setTaxonomy(data);
      })
      .catch(() => active && setError("Could not load form options. Refresh to try again."));
    return () => {
      active = false;
    };
  }, []);

  return { taxonomy, error };
}

export function usePlans() {
  const [plans, setPlans] = useState(cachedPlans);
  useEffect(() => {
    if (cachedPlans) return;
    let active = true;
    apiFetch("/meta/plans", { auth: false })
      .then((data) => {
        cachedPlans = data;
        if (active) setPlans(data);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);
  return plans;
}
