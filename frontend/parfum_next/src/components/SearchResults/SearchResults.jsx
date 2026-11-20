// components/SearchResults/SearchResults.jsx
"use client";
import React from "react";
import Link from "next/link";
import ProductCard from "@/components/ProductCard/ProductCard";
import { useLocale } from "@/context/LocaleContext";
import styles from './SearchResults.module.scss'

export default function SearchResults({ results, loading, messages = {} }) {
    const { locale } = useLocale();

    if (loading) return <p>{messages.loading || "Загрузка..."}</p>;

    const hasProducts = results.products.length > 0;
    const hasCategories = results.categories.length > 0;
    const hasBrands = results.brands.length > 0;
    const hasNothing = !hasProducts && !hasCategories && !hasBrands;

    return (
        <>
            {hasNothing && <p>{messages.noResults || "Ничего не найдено"}</p>}

            {hasProducts && (
                <section className={styles.search__wrapper}>
                    <ul>
                        {results.products.map(p => (
                            <ProductCard key={p.id} product={p} />
                        ))}
                    </ul>
                </section>
            )}

            {hasCategories && (
                <section className={styles.search__wrapper}>
                    <ul>
                        {results.categories.map(c => (
                            <li key={c.id}>
                                <Link href={`/${locale}/categories/${c.slug}`}>
                                    {c.translations?.[locale]?.name || "Без названия"}
                                </Link>
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            {hasBrands && (
                <section className={styles.search__wrapper}>
                    <ul>
                        {results.brands.map(b => (
                            <li key={b.id}>
                                <Link href={`/${locale}/brands/${b.slug}`}>
                                    {b.name || "Без названия"}
                                </Link>
                            </li>
                        ))}
                    </ul>
                </section>
            )}
        </>
    );
}
