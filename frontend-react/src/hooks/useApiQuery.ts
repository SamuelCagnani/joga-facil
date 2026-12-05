import { useCallback, useEffect, useRef, useState } from 'react';
import type { DependencyList } from 'react';

interface UseApiQueryOptions {
  enabled?: boolean;
}

interface QueryState<T> {
  data: T | null;
  loading: boolean;
  error: unknown;
}

export function useApiQuery<T>(
  loader: () => Promise<T>,
  deps: DependencyList = [],
  options: UseApiQueryOptions = {},
) {
  const { enabled = true } = options;
  const [state, setState] = useState<QueryState<T>>({
    data: null,
    loading: enabled,
    error: null,
  });

  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  const requestId = useRef(0);
  const mounted = useRef(false);

  const run = useCallback(async () => {
    const id = ++requestId.current;
    setState((previous) => ({
      data: previous.data,
      loading: true,
      error: null,
    }));

    try {
      const data = await loaderRef.current();
      if (mounted.current && id === requestId.current) {
        setState({ data, loading: false, error: null });
      }
    } catch (error) {
      if (mounted.current && id === requestId.current) {
        setState((previous) => ({
          data: previous.data,
          loading: false,
          error,
        }));
      }
    }
  }, []);

  useEffect(() => {
    mounted.current = true;

    if (enabled) {
      void run();
    } else {
      setState({ data: null, loading: false, error: null });
    }

    return () => {
      mounted.current = false;
    };
  }, [enabled, run, ...deps]);

  const refetch = useCallback(() => {
    if (enabled) {
      return run();
    }
    return Promise.resolve();
  }, [enabled, run]);

  return {
    data: state.data,
    loading: state.loading,
    error: state.error,
    refetch,
  };
}
