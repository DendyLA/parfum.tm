'use client';

import React, { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { usePathname } from "next/navigation";
import ProductCard from "@/components/ProductCard/ProductCard";
import styles from "./InfinityProductsList.module.scss";
import { getProducts, getCategoryTree } from "@/lib/endpoints";
import { useMessages } from "@/hooks/useMessages";
import { useLocale } from "@/context/LocaleContext";
import {
	readInfiniteListState,
	restoreInfiniteListPosition,
	writeInfiniteListState,
} from "@/lib/infiniteListPersistence";

const PAGE_SIZE = 10;
const STORAGE_PREFIX = "parfum:category-list:";

function parseFilters(filtersKey) {
	try {
		return JSON.parse(filtersKey);
	} catch {
		return {};
	}
}

function flattenTree(node) {
	let result = [node.id];

	if (node.children && node.children.length > 0) {
		node.children.forEach(child => {
			result = result.concat(flattenTree(child));
		});
	}

	return result;
}

export default function ProductsByCategory({ categoryId, filters = {} }) {
	const pathname = usePathname();
	const { locale } = useLocale();
	const messages = useMessages("productsByCategory", locale);

	const [products, setProducts] = useState([]);
	const [queue, setQueue] = useState([]);
	const [loading, setLoading] = useState(false);
	const [hasMore, setHasMore] = useState(true);

	const loaderRef = useRef(null);
	const productsRef = useRef([]);
	const queueRef = useRef([]);
	const loadingRef = useRef(false);
	const hasMoreRef = useRef(true);
	const requestIdRef = useRef(0);
	const pendingScrollRef = useRef(null);
	const pendingProductIdRef = useRef(null);
	const lastReturnProductIdRef = useRef(null);

	const filtersKey = JSON.stringify(filters ?? {});
	const storageKey = useMemo(
		() => `${STORAGE_PREFIX}${pathname || ""}:${categoryId || ""}:${filtersKey}:${PAGE_SIZE}`,
		[pathname, categoryId, filtersKey]
	);

	const saveState = useCallback((scrollY = window.scrollY, returnProductId) => {
		if (!productsRef.current.length && !queueRef.current.length) return;

		const nextReturnProductId = returnProductId === undefined
			? lastReturnProductIdRef.current
			: returnProductId;

		if (returnProductId !== undefined) {
			lastReturnProductIdRef.current = returnProductId ?? null;
		}

		const nextState = {
			products: productsRef.current,
			queue: queueRef.current,
			hasMore: hasMoreRef.current,
			scrollY,
		};

		if (nextReturnProductId !== undefined && nextReturnProductId !== null) {
			nextState.returnProductId = nextReturnProductId;
		}

		writeInfiniteListState(storageKey, nextState);
	}, [storageKey]);

	useEffect(() => {
		if (!categoryId) return;

		const savedState = readInfiniteListState(storageKey);
		const savedProducts = savedState?.products?.length
			? savedState.products
			: [];
		const savedQueue = Array.isArray(savedState?.queue)
			? savedState.queue
			: null;

		if (savedState && savedQueue) {
			const nextHasMore = savedState.hasMore ?? savedQueue.length > 0;

			requestIdRef.current += 1;
			loadingRef.current = false;
			hasMoreRef.current = nextHasMore;
			productsRef.current = savedProducts;
			queueRef.current = savedQueue;
			pendingScrollRef.current = savedState.scrollY || null;
			pendingProductIdRef.current = savedState.returnProductId ?? null;
			lastReturnProductIdRef.current = savedState.returnProductId ?? null;

			setProducts(savedProducts);
			setQueue(savedQueue);
			setHasMore(nextHasMore);
			setLoading(false);
			return;
		}

		requestIdRef.current += 1;
		loadingRef.current = false;
		hasMoreRef.current = true;
		productsRef.current = [];
		queueRef.current = [];
		pendingScrollRef.current = null;
		pendingProductIdRef.current = null;
		lastReturnProductIdRef.current = null;

		setProducts([]);
		setQueue([]);
		setHasMore(true);
		setLoading(false);

		const requestId = requestIdRef.current;

		getCategoryTree(categoryId)
			.then(tree => {
				if (requestId !== requestIdRef.current) return;

				const ids = flattenTree(tree);
				const nextQueue = ids.map(id => ({ id, page: 1 }));

				if (nextQueue.length === 0) {
					hasMoreRef.current = false;
					setHasMore(false);
					return;
				}

				queueRef.current = nextQueue;
				setQueue(nextQueue);
			})
			.catch(err => {
				if (requestId !== requestIdRef.current) return;

				console.error("Ошибка дерева категорий:", err);
				hasMoreRef.current = false;
				setHasMore(false);
			});
	}, [categoryId, filtersKey, storageKey]);

	const loadMore = useCallback(async () => {
		if (loadingRef.current || queueRef.current.length === 0) return;

		const requestId = requestIdRef.current;
		const requestFilters = parseFilters(filtersKey);
		let workingQueue = [...queueRef.current];

		loadingRef.current = true;
		setLoading(true);

		try {
			while (workingQueue.length > 0) {
				const current = workingQueue[0];
				const data = await getProducts({
					page: current.page,
					pageSize: PAGE_SIZE,
					category: current.id,
					...requestFilters,
				});

				if (requestId !== requestIdRef.current) return;

				const items = Array.isArray(data) ? data : [];

				if (items.length === 0) {
					workingQueue = workingQueue.slice(1);
					queueRef.current = workingQueue;
					setQueue(workingQueue);
					continue;
				}

				const nextQueue = [...workingQueue];
				nextQueue[0] = { ...nextQueue[0], page: nextQueue[0].page + 1 };
				queueRef.current = nextQueue;
				hasMoreRef.current = true;

				setProducts(prev => {
					const newItems = items.filter(
						item => !prev.some(product => product.id === item.id)
					);
					return [...prev, ...newItems];
				});
				setQueue(nextQueue);
				setHasMore(true);
				return;
			}

			queueRef.current = [];
			hasMoreRef.current = false;
			setQueue([]);
			setHasMore(false);
		} catch (err) {
			console.warn("Ошибка загрузки категории:", err);
			queueRef.current = workingQueue.slice(1);
			setQueue(queueRef.current);
		} finally {
			if (requestId === requestIdRef.current) {
				loadingRef.current = false;
				setLoading(false);
			}
		}
	}, [filtersKey]);

	useEffect(() => {
		productsRef.current = products;

		if (!pendingScrollRef.current && !pendingProductIdRef.current) {
			saveState();
		}
	}, [products, hasMore, saveState]);

	useEffect(() => {
		queueRef.current = queue;
		hasMoreRef.current = hasMore;

		if (!pendingScrollRef.current && !pendingProductIdRef.current) {
			saveState();
		}
	}, [queue, hasMore, saveState]);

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
		if (products.length === 0 && queue.length > 0 && !loadingRef.current) {
			loadMore();
		}
	}, [products.length, queue.length, loadMore]);

	useEffect(() => {
		if (queue.length === 0 && !loading) {
			hasMoreRef.current = false;
			setHasMore(false);
		}
	}, [queue.length, loading]);

	useEffect(() => {
		const node = loaderRef.current;
		if (!node || !hasMore) return;

		const loadIfNearViewport = () => {
			const rect = node.getBoundingClientRect();
			const viewportHeight = window.innerHeight || document.documentElement.clientHeight;

			if (rect.top <= viewportHeight + 700) {
				loadMore();
			}
		};

		const observer = new IntersectionObserver(
			entries => {
				if (entries.some(entry => entry.isIntersecting)) {
					loadMore();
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
	}, [loadMore, hasMore]);

	const showNoProducts = !loading && products.length === 0 && !hasMore;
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
					{loading && <span>{messages.loadingProducts}</span>}
				</div>
			)}

			{!hasMore && products.length > 0 && (
				<p className={styles.products__info}>{messages.noMoreProducts}</p>
			)}

			{showNoProducts && (
				<p className={styles.products__info}>{messages.productsNotFound}</p>
			)}
		</>
	);
}
