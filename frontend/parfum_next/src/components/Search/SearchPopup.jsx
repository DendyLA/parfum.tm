'use client';
import React from "react";
import Link from "next/link";
import styles from "./SearchPopup.module.scss";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";

function Highlight({ text, query }) {
    const value = text || "";
    const words = query
        .toLowerCase()
        .split(/\s+/)
        .filter(word => word.length >= 2)
        .sort((a, b) => b.length - a.length);

    const word = words.find(item => value.toLowerCase().includes(item));
    if (!word) return value;

    const index = value.toLowerCase().indexOf(word);
    return (
        <>
            {value.slice(0, index)}
            <mark className={styles.searchPopup__mark}>{value.slice(index, index + word.length)}</mark>
            {value.slice(index + word.length)}
        </>
    );
}

function ResultGroup({ title, items, renderItem }) {
    if (!items.length) return null;

    return (
        <section className={styles.searchPopup__group}>
            <div className={styles.searchPopup__groupTitle}>{title}</div>
            <ul className={styles.searchPopup__list}>{items.map(renderItem)}</ul>
        </section>
    );
}

export default function SearchPopup({ query, results, loading, onLinkClick }) {
    const { locale } = useLocale();
    const messages = useMessages("searchPopup", locale);

    if (!query) return null;
    if (loading) return (
        <div className={styles.searchPopup} onMouseDown={e => e.preventDefault()}>
            <p>{messages.loading}</p>
        </div>
    );

    const products = results.products?.slice(0, 4) || [];
    const brands = results.brands?.slice(0, 3) || [];
    const categories = results.categories?.slice(0, 3) || [];
    const hasResults = products.length > 0 || brands.length > 0 || categories.length > 0;
    const withLocale = (path) => `/${locale}${path}`;

    return (
        <div
            className={styles.searchPopup}
            onMouseDown={e => e.preventDefault()}
        >
            {!hasResults && <p>{messages.notFound}</p>}
            {hasResults && (
                <>
                    <ResultGroup
                        title={messages.brands || "Бренды"}
                        items={brands}
                        renderItem={(brand) => (
                            <li key={`brand-${brand.id}`}>
                                <Link href={withLocale(`/brands/${brand.slug}`)} onClick={onLinkClick}>
                                    <span className={styles.searchPopup__itemTitle}>
                                        <Highlight text={brand.name || messages.noTitle} query={query} />
                                    </span>
                                </Link>
                            </li>
                        )}
                    />

                    <ResultGroup
                        title={messages.products || "Товары"}
                        items={products}
                        renderItem={(product) => {
                            const title = product.translations?.[locale]?.name || messages.noTitle;
                            const brand = product.brand?.name;
                            return (
                                <li key={`product-${product.id}`}>
                                    <Link href={withLocale(`/products/${product.slug}`)} onClick={onLinkClick}>
                                        <span className={styles.searchPopup__itemTitle}>
                                            <Highlight text={title} query={query} />
                                        </span>
                                        {brand && (
                                            <span className={styles.searchPopup__itemMeta}>
                                                <Highlight text={brand} query={query} />
                                            </span>
                                        )}
                                    </Link>
                                </li>
                            );
                        }}
                    />

                    <ResultGroup
                        title={messages.categories || "Категории"}
                        items={categories}
                        renderItem={(category) => {
                            const title = category.translations?.[locale]?.name || messages.noTitle;
                            return (
                                <li key={`category-${category.id}`}>
                                    <Link href={withLocale(`/categories/${category.slug}`)} onClick={onLinkClick}>
                                        <span className={styles.searchPopup__itemTitle}>
                                            <Highlight text={title} query={query} />
                                        </span>
                                    </Link>
                                </li>
                            );
                        }}
                    />
                </>
            )}
            {hasResults && (
                <Link
                    href={withLocale(`/search?q=${encodeURIComponent(query)}`)}
                    className={styles.searchPopup__all}
                    onClick={onLinkClick}
                >
                    {messages.showAllResults}
                </Link>
            )}
        </div>
    );
}
