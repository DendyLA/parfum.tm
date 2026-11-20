'use client';
import React, { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { usePathname } from "next/navigation";
import ProductCard from "@/components/ProductCard/ProductCard";
import styles from "./InfinityProductsList.module.scss";
import { getProductsByBrand } from "@/lib/endpoints";
import SkeletonList from "../SkeletonList/SkeletonList";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import {
    readInfiniteListState,
    restoreInfiniteListPosition,
    writeInfiniteListState,
} from "@/lib/infiniteListPersistence";

const PAGE_SIZE = 5;
const STORAGE_PREFIX = "parfum:brand-list:";

export default function ProductsByBrand({ brandId, filters = {} }) {
    const pathname = usePathname();
    const { locale } = useLocale();
    const messages = useMessages("productsByBrand", locale);

    const [products, setProducts] = useState([]);
    const [loading, setLoading] = useState(false);
    const [hasMore, setHasMore] = useState(true);

    const loaderRef = useRef(null);
    const pageRef = useRef(1);
    const requestIdRef = useRef(0);
    const loadingRef = useRef(false);   // ✅ ref-копия loading
    const hasMoreRef = useRef(true);    // ✅ ref-копия hasMore
    const productsRef = useRef([]);
    const pendingScrollRef = useRef(null);
    const pendingProductIdRef = useRef(null);
    const lastReturnProductIdRef = useRef(null);

    const filtersKey = JSON.stringify(filters);
    const storageKey = useMemo(
        () => `${STORAGE_PREFIX}${pathname || ""}:${brandId || ""}:${filtersKey}:${PAGE_SIZE}`,
        [pathname, brandId, filtersKey]
    );

    const saveState = useCallback((scrollY = window.scrollY, returnProductId) => {
        if (!productsRef.current.length) return;

        const nextReturnProductId = returnProductId === undefined
            ? lastReturnProductIdRef.current
            : returnProductId;

        if (returnProductId !== undefined) {
            lastReturnProductIdRef.current = returnProductId ?? null;
        }

        const nextState = {
            products: productsRef.current,
            page: pageRef.current,
            hasMore: hasMoreRef.current,
            scrollY,
        };

        if (nextReturnProductId !== undefined && nextReturnProductId !== null) {
            nextState.returnProductId = nextReturnProductId;
        }

        writeInfiniteListState(storageKey, nextState);
    }, [storageKey]);

    // ============================
    // СБРОС
    // ============================
    useEffect(() => {
        if (!brandId) return;

        const savedState = readInfiniteListState(storageKey);
        const savedProducts = savedState?.products?.length
            ? savedState.products
            : [];
        const nextHasMore = savedState?.hasMore ?? true;

        pageRef.current = savedState?.page || 1;
        requestIdRef.current++;
        loadingRef.current = false;
        hasMoreRef.current = nextHasMore;
        productsRef.current = savedProducts;
        pendingScrollRef.current = savedState?.scrollY || null;
        pendingProductIdRef.current = savedState?.returnProductId ?? null;
        lastReturnProductIdRef.current = savedState?.returnProductId ?? null;

        setProducts(savedProducts);
        setHasMore(nextHasMore);
        setLoading(false);
    }, [brandId, filtersKey, storageKey]);

    // ============================
    // ЗАГРУЗКА
    // ============================
    const loadMore = useCallback(async () => {
        // ✅ Читаем из ref, не из state — нет лишних зависимостей
        if (!brandId || loadingRef.current || !hasMoreRef.current) return;

        const currentRequestId = ++requestIdRef.current;
        loadingRef.current = true;
        setLoading(true);

        try {
            const data = await getProductsByBrand({
                brandId,
                page: pageRef.current,
                pageSize: PAGE_SIZE,
                ...filters
            });

            if (currentRequestId !== requestIdRef.current) return;

            const items = Array.isArray(data?.results)
                ? data.results
                : Array.isArray(data)
                ? data
                : [];

            if (items.length === 0) {
                hasMoreRef.current = false;
                setHasMore(false);
                return;
            }

            setProducts(prev => {
                const newItems = items.filter(
                    item => !prev.some(product => product.id === item.id)
                );
                return [...prev, ...newItems];
            });
            pageRef.current += 1;

        } catch (e) {
            console.error("Ошибка загрузки товаров:", e);
            hasMoreRef.current = false;
            setHasMore(false);
        } finally {
            if (currentRequestId === requestIdRef.current) {
                loadingRef.current = false;
                setLoading(false);
            }
        }
    }, [brandId, filtersKey]); // ✅ только стабильные зависимости

    useEffect(() => {
        productsRef.current = products;

        if (!pendingScrollRef.current && !pendingProductIdRef.current) {
            saveState();
        }
    }, [products, hasMore, saveState]);

    useEffect(() => {
        const scrollY = pendingScrollRef.current;
        const productId = pendingProductIdRef.current;
        if ((!scrollY && !productId) || products.length === 0) return;

        return restoreInfiniteListPosition({ productId, scrollY }, () => {
            pendingScrollRef.current = null;
            pendingProductIdRef.current = null;
            lastReturnProductIdRef.current = null;
            saveState(window.scrollY, null);
        });
    }, [products.length, saveState]);

    useEffect(() => {
        let animationFrame = 0;

        const scheduleSave = () => {
            if (animationFrame) return;

            animationFrame = requestAnimationFrame(() => {
                animationFrame = 0;
                saveState(window.scrollY);
            });
        };

        window.addEventListener("scroll", scheduleSave, { passive: true });
        window.addEventListener("pagehide", scheduleSave);

        return () => {
            if (animationFrame) cancelAnimationFrame(animationFrame);
            window.removeEventListener("scroll", scheduleSave);
            window.removeEventListener("pagehide", scheduleSave);
            saveState(window.scrollY);
        };
    }, [saveState]);

    // первая загрузка
    useEffect(() => {
        if (!brandId) return;
        if (products.length > 0) return;
        loadMore();
    }, [brandId, filtersKey, loadMore, products.length]);

    // infinite scroll
    useEffect(() => {
        const el = loaderRef.current;
        if (!el) return;

        const observer = new IntersectionObserver(
            entries => {
                if (entries[0].isIntersecting) loadMore();
            },
            { threshold: 0.1 }
        );

        observer.observe(el);
        return () => observer.disconnect();
    }, [loadMore]);

    const handleOpenProduct = useCallback((productId) => {
        saveState(window.scrollY, productId);
    }, [saveState]);

    return (
        <>
            <ul className={styles.products}>
                {products.map(product => (
                    <ProductCard
                        key={product.id}
                        product={product}
                        onOpenProduct={handleOpenProduct}
                    />
                ))}
            </ul>
            {hasMore && <div ref={loaderRef} style={{ height: 20 }} />}
            {loading && <SkeletonList count={5} />}
            {!hasMore && products.length > 0 && (
                <p className={styles.products__info}>{messages.noMoreProducts}</p>
            )}
            {!hasMore && products.length === 0 && (
                <p className={styles.products__info}>{messages.noProducts}</p>
            )}
        </>
    );
}
