"use client";

import React, { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { searchProducts } from "@/lib/endpoints";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import SearchResults from "@/components/SearchResults/SearchResults";
import RecentViewedClient from "@/components/RecentViewed/RecentViewed";
import styles from "./page.module.scss";

const PAGE_SIZE = 24;
const MAX_RESULTS = 1000;
const EMPTY_RESULTS = { products: [], categories: [], brands: [] };
const RESULT_TYPES = ["products", "categories", "brands"];
const EMPTY_HAS_MORE = { products: false, categories: false, brands: false };

export default function SearchPage() {
    const params = useSearchParams();
    const query = params.get("q")?.trim() || "";
    const { locale } = useLocale();
    const messages = useMessages("search", locale);
    const [limitState, setLimitState] = useState({ query: "", limit: PAGE_SIZE });
    const [searchState, setSearchState] = useState({
        query: "",
        results: EMPTY_RESULTS,
        hasMore: EMPTY_HAS_MORE,
        loadedLimit: 0,
        error: false,
    });
    const [loading, setLoading] = useState(false);
    const [retry, setRetry] = useState(0);
    const [activeTab, setActiveTab] = useState("products");
    const visibleLimit = limitState.query === query ? limitState.limit : PAGE_SIZE;
    const currentState = searchState.query === query ? searchState : null;
    const results = currentState?.results || EMPTY_RESULTS;
    const hasMore = currentState?.hasMore || EMPTY_HAS_MORE;
    const initialLoading = Boolean(query) && (!currentState || (loading && currentState.loadedLimit === 0));

    useEffect(() => {
        setActiveTab("products");
    }, [query]);

    useEffect(() => {
        if (!query) return;

        let alive = true;
        setLoading(true);

        searchProducts(query, Math.min(MAX_RESULTS, visibleLimit + 1), true)
            .then((data) => {
                if (!alive) return;
                const nextResults = {};
                const nextHasMore = {};
                for (const type of RESULT_TYPES) {
                    const items = Array.isArray(data[type]) ? data[type] : [];
                    nextResults[type] = items.slice(0, visibleLimit);
                    nextHasMore[type] = visibleLimit < MAX_RESULTS && items.length > visibleLimit;
                }
                setSearchState({
                    query,
                    results: nextResults,
                    hasMore: nextHasMore,
                    loadedLimit: visibleLimit,
                    error: false,
                });
            })
            .catch((error) => {
                if (!alive) return;
                console.error(error);
                setSearchState((previous) => ({
                    query,
                    results: previous.query === query ? previous.results : EMPTY_RESULTS,
                    hasMore: previous.query === query ? previous.hasMore : EMPTY_HAS_MORE,
                    loadedLimit: visibleLimit,
                    error: true,
                }));
            })
            .finally(() => {
                if (alive) setLoading(false);
            });

        return () => { alive = false; };
    }, [query, visibleLimit, retry]);

    useEffect(() => {
        if (results[activeTab]?.length > 0) return;
        const nextTab = RESULT_TYPES.find((type) => results[type]?.length > 0);
        if (nextTab && nextTab !== activeTab) setActiveTab(nextTab);
    }, [results, activeTab]);

    const tabs = RESULT_TYPES.map((type) => ({
        key: type,
        label: `${messages.tabs?.[type] || type} (${results[type].length}${hasMore[type] ? "+" : ""})`,
    }));
    const filteredResults = {
        products: activeTab === "products" ? results.products : [],
        categories: activeTab === "categories" ? results.categories : [],
        brands: activeTab === "brands" ? results.brands : [],
    };

    const handleLoadMore = () => {
        if (loading || !hasMore[activeTab]) return;
        setLimitState({ query, limit: Math.min(MAX_RESULTS, visibleLimit + PAGE_SIZE) });
    };

    return (
        <div className={styles.search}>
            <div className={`${styles.search__box} container`}>
                <h1 className={styles.search__title}>
                    {`${messages.title} "${query}"`}
                </h1>

                <div className={styles.search__tabs}>
                    {tabs.map((tab) => (
                        <button
                            key={tab.key}
                            type="button"
                            className={`${styles.search__tab} ${activeTab === tab.key ? styles.active : ""}`}
                            onClick={() => setActiveTab(tab.key)}
                            aria-pressed={activeTab === tab.key}
                        >
                            {tab.label}
                        </button>
                    ))}
                </div>

                {currentState?.error && <p role="alert">{messages.error}</p>}
                {currentState?.error && (
                    <button type="button" className={styles.search__loadMore} onClick={() => setRetry((value) => value + 1)}>
                        {messages.retry}
                    </button>
                )}
                {!currentState?.error || results[activeTab].length > 0 ? (
                    <SearchResults results={filteredResults} loading={initialLoading} messages={messages} />
                ) : null}

                {!currentState?.error && hasMore[activeTab] && (
                    <button
                        type="button"
                        className={styles.search__loadMore}
                        onClick={handleLoadMore}
                        disabled={loading}
                    >
                        {loading ? messages.loading : messages.loadMore}
                    </button>
                )}
            </div>
            <RecentViewedClient />
        </div>
    );
}
