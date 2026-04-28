/**
 * Hook genérico para llamadas API con estado de carga y error.
 *
 * Uso:
 *   const { data, loading, error, refetch } = useApi(getHeatmapData);
 *   const { data } = useApi(() => getScoresByCountry("BR"), ["BR"]);
 */

import { useState, useEffect, useCallback } from "react";

export default function useApi(apiFn, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await apiFn();
      setData(result);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Error desconocido");
    } finally {
      setLoading(false);
    }
    
  }, deps);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  return { data, loading, error, refetch: fetchData };
}
