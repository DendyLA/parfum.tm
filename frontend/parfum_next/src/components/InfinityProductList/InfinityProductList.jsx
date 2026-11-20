'use client';

import React, { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { usePathname } from "next/navigation";
import ProductCard from "@/components/ProductCard/ProductCard";
import styles from "./InfinityProductsList.module.scss";
import { getProducts, getCategoryProducts } from "@/lib/endpoints";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import {
	readInfiniteListState,
	restoreInfiniteListPosition,
	writeInfiniteListState,
} from "@/lib/infiniteListPersistence";

const EMPTY_PRODUCTS = [];
const DEFAULT_PAGE_SIZE = 10;
const STORAGE_PREFIX = "parfum:infinite-list:";

function parseFilters(filtersKey) {
	try {
		return JSON.parse(filtersKey);
	} catch {
		return {};
	}
}

function getNextPage(productsLength, pageSize) {
	if (productsLength < 1) return 1;
	return Math.floor(productsLength / pageSize) + 1;
}

export default function InfiniteProductList({
	categoryId,
	filters = {},
	initialProducts = EMPTY_PRODUCTS,
	pageSize = DEFAULT_PAGE_SIZE,
}) {
	const pathname = usePathname();
	const [products, setProducts] = useState(initialProducts);
	const [loading, setLoading] = useState(false);
	const [hasMore, setHasMore] = useState(true);

	const loaderRef = useRef(null);
	const pageRef = useRef(initialProducts.length > 0 ? 2 : 1);
	const loadingRef = useRef(false);
	const hasMoreRef = useRef(true);
	const requestIdRef = useRef(0);
	const productsRef = useRef(initialProducts);
	const pendingScrollRef = useRef(null);
	const pendingProductIdRef = useRef(null);
	const lastReturnProductIdRef = useRef(null);
	const filtersKey = JSON.stringify(filters ?? {});
	const storageKey = useMemo(
		() => `${STORAGE_PREFIX}${pathname || ""}:${categoryId || ""}:${filtersKey}:${pageSize}`,
		[pathname, categoryId, filtersKey, pageSize]
	);

	const saveState = useCallback((scrollY = window.scrollY, returnProductId) => {
		const currentProducts = productsRef.current;
		if (!currentProducts.length) return;

		const nextReturnProductId = returnProductId === undefined
			? lastReturnProductIdRef.current
			: returnProductId;

		if (returnProductId !== undefined) {
			lastReturnProductIdRef.current = returnProductId ?? null;
		}

		const nextState = {
			products: currentProducts,
			page: pageRef.current,
			hasMore: hasMoreRef.current,
			scrollY,
		};

		if (nextReturnProductId !== undefined && nextReturnProductId !== null) {
			nextState.returnProductId = nextReturnProductId;
		}

		writeInfiniteListState(storageKey, nextState);
	}, [storageKey]);

	const loadProducts = useCallback(async () => {
		if (loadingRef.current || !hasMoreRef.current) return;

		const requestId = requestIdRef.current;
		loadingRef.current = true;
		setLoading(true);

		try {
			const requestFilters = parseFilters(filtersKey);
			const data = categoryId
				? await getCategoryProducts(categoryId, {
					page: pageRef.current,
					pageSize,
					...requestFilters,
				})
				: await getProducts({
					page: pageRef.current,
					pageSize,
					...requestFilters,
				});

			if (requestId !== requestIdRef.current) return;

			const items = Array.isArray(data) ? data : [];

			if (items.length === 0) {
				hasMoreRef.current = false;
				setHasMore(false);
				return;
			}

			setProducts(prev => {
				const newProducts = items.filter(
					item => !prev.some(product => product.id === item.id)
				);
				return [...prev, ...newProducts];
			});

			pageRef.current += 1;

			if (items.length < pageSize) {
				hasMoreRef.current = false;
				setHasMore(false);
			}
		} catch (e) {
			console.error("Ошибка загрузки продуктов:", e);
			hasMoreRef.current = false;
			setHasMore(false);
		} finally {
			if (requestId === requestIdRef.current) {
				loadingRef.current = false;
				setLoading(false);
			}
		}
	}, [categoryId, filtersKey, pageSize]);

	useEffect(() => {
		const savedState = readInfiniteListState(storageKey);
		const savedProducts = savedState?.products?.length
			? savedState.products
			: null;
		const nextProducts = savedProducts || initialProducts;
		const hasInitialProducts = nextProducts.length > 0;
		const nextHasMore = hasInitialProducts
			? savedState?.hasMore ?? nextProducts.length >= pageSize
			: true;

		pageRef.current = savedState?.page || getNextPage(nextProducts.length, pageSize);
		requestIdRef.current += 1;
		loadingRef.current = false;
		hasMoreRef.current = nextHasMore;
		productsRef.current = nextProducts;
		pendingScrollRef.current = savedState?.scrollY || null;
		pendingProductIdRef.current = savedState?.returnProductId ?? null;
		lastReturnProductIdRef.current = savedState?.returnProductId ?? null;

		setProducts(nextProducts);
		setHasMore(nextHasMore);
		setLoading(false);
	}, [categoryId, filtersKey, initialProducts, pageSize, storageKey]);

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

	useEffect(() => {
		if (products.length === 0 && hasMoreRef.current && !loadingRef.current) {
			loadProducts();
		}
	}, [products.length, loadProducts]);

	useEffect(() => {
		const node = loaderRef.current;
		if (!node || !hasMore) return;

		const loadIfNearViewport = () => {
			const rect = node.getBoundingClientRect();
			const viewportHeight = window.innerHeight || document.documentElement.clientHeight;

			if (rect.top <= viewportHeight + 700) {
				loadProducts();
			}
		};

		const observer = new IntersectionObserver(
			entries => {
				if (entries.some(entry => entry.isIntersecting)) {
					loadProducts();
				}
			},
			{ rootMargin: "500px 0px", threshold: 0 }
		);

		observer.observe(node);
		loadIfNearViewport();
		window.addEventListener("scroll", loadIfNearViewport, { passive: true });
		window.addEventListener("resize", loadIfNearViewport);

		return () => {
			observer.disconnect();
			window.removeEventListener("scroll", loadIfNearViewport);
			window.removeEventListener("resize", loadIfNearViewport);
		};
	}, [loadProducts, hasMore]);

	const { locale } = useLocale();
	const messages = useMessages("infinityProductList", locale);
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

			{hasMore && (
				<div ref={loaderRef} className={styles.products__loader}>
					{loading && <span>{messages.loadingProducts || "Загрузка..."}</span>}
				</div>
			)}

			{!hasMore && (
				<p className={styles.products__info}>{messages.noMoreProducts}</p>
			)}
		</>
	);
}
