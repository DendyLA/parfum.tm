'use client';
import { useState, useEffect, useRef } from 'react';
import { apiFetch } from '@/lib/api';

export function useSearch(limit = 3) {
    const [query, setQuery] = useState('');
    const [results, setResults] = useState({ products: [], categories: [], brands: [] });
    const [loading, setLoading] = useState(false);
    const abortRef = useRef(null);

    useEffect(() => {
        if (!query || query.trim().length < 3) { // минимум 3 символа без пробелов
            setResults({ products: [], categories: [], brands: [] });
            return;
        }

        const timer = setTimeout(async () => {
            if (abortRef.current) {
                abortRef.current.abort();
            }
            abortRef.current = new AbortController();

            setLoading(true);
            try {
                const params = new URLSearchParams();
                params.append('search', query.trim());
                params.append('limit', limit);
                const data = await apiFetch(
                    `/products/search/?${params.toString()}`,
                    { signal: abortRef.current.signal }
                );
                setResults(data);
            } catch (e) {
                if (e.name === 'AbortError') return;
                console.error('Ошибка поиска:', e);
                setResults({ products: [], categories: [], brands: [] });
            } finally {
                setLoading(false);
            }
        }, 500);

        return () => clearTimeout(timer);
    }, [query, limit]);

    return { query, setQuery, results, loading };
}