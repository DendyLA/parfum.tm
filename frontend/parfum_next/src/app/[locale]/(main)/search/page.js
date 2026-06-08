"use client";
import React, { useState, useEffect } from "react";
import { useSearchParams } from "next/navigation";
import { searchProducts } from "@/lib/endpoints";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import SearchResults from "@/components/SearchResults/SearchResults";
import RecentViewedClient from "@/components/RecentViewed/RecentViewed";
import styles from './page.module.scss'

export default function SearchPage() {
    const params = useSearchParams();
    const query = params.get("q") || "";
    const { locale } = useLocale();
    const messages = useMessages("search", locale);
    const [results, setResults] = useState({ products: [], categories: [], brands: [] });
    const [loading, setLoading] = useState(false);
    const [activeTab, setActiveTab] = useState('products');

    useEffect(() => {
        if (!query) return;
        const fetchData = async () => {
            setLoading(true);
            try {
                const data = await searchProducts(query, 1000, true);
                setResults(data);
            } catch (err) {
                console.error(err);
                setResults({ products: [], categories: [], brands: [] });
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [query]);

    useEffect(() => {
        if (results[activeTab]?.length > 0) return;

        const nextTab = ['products', 'brands', 'categories'].find(
            key => results[key]?.length > 0
        );

        if (nextTab && nextTab !== activeTab) {
            setActiveTab(nextTab);
        }
    }, [results, activeTab]);

    const tabs = [
		{ key: 'products', label: `${messages.tabs?.products || 'Товары'} (${results.products.length})` },
		{ key: 'categories', label: `${messages.tabs?.categories || 'Категории'} (${results.categories.length})` },
		{ key: 'brands', label: `${messages.tabs?.brands || 'Бренды'} (${results.brands.length})` },
	];

    const filteredResults = {
        products: activeTab === 'products' ? results.products : [],
        categories: activeTab === 'categories' ? results.categories : [],
        brands: activeTab === 'brands' ? results.brands : [],
    };

    return (
        <div className={styles.search}>
            <div className={`${styles.search__box} container`}>
                <h1 className={styles.search__title}>
                    {`${messages.title} "${query}"`}
                </h1>

                <div className={styles.search__tabs}>
                    {tabs.map(tab => (
                        <button
                            key={tab.key}
                            className={`${styles.search__tab} ${activeTab === tab.key ? styles.active : ''}`}
                            onClick={() => setActiveTab(tab.key)}
                        >
                            {tab.label}
                        </button>
                    ))}
                </div>

                <SearchResults results={filteredResults} loading={loading} messages={messages}/>
            </div>
            <RecentViewedClient/>
        </div>
    );
}
