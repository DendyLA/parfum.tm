'use client';

import { useEffect, useRef, useState } from "react";
import { Search, ShoppingBasket, X } from "lucide-react";
import { useRouter } from "next/navigation";

import Cart from "../Cart/Cart";
import SearchPopup from "../Search/SearchPopup";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import { useSearch } from "@/hooks/useSearch";
import styles from "./FloatingActions.module.scss";

export default function FloatingActions() {
	const { locale } = useLocale();
	const messages = useMessages("header", locale);
	const router = useRouter();
	const { query, setQuery, results, loading } = useSearch();
	const [searchOpen, setSearchOpen] = useState(false);
	const [cartOpen, setCartOpen] = useState(false);
	const searchRef = useRef(null);

	useEffect(() => {
		const handleClickOutside = (event) => {
			if (searchRef.current && !searchRef.current.contains(event.target)) {
				setSearchOpen(false);
			}
		};

		document.addEventListener("mousedown", handleClickOutside);
		return () => document.removeEventListener("mousedown", handleClickOutside);
	}, []);

	const closeSearch = () => {
		setSearchOpen(false);
		setQuery("");
	};

	const handleSearchKeyDown = (event) => {
		if (event.key !== "Enter" || !query.trim()) return;

		router.push(`/${locale}/search?q=${encodeURIComponent(query.trim())}`);
		closeSearch();
	};

	return (
		<>
			<div className={styles.floatingActions}>
				<div
					className={styles.floatingActions__search}
					ref={searchRef}
				>
					{searchOpen && (
						<div className={styles.floatingActions__panel}>
							<div className={styles.floatingActions__inputWrap}>
								<input
									type="text"
									value={query}
									onChange={(event) => setQuery(event.target.value)}
									onKeyDown={handleSearchKeyDown}
									placeholder={messages.searchPlaceholder}
									className={styles.floatingActions__input}
									autoFocus
								/>
								{query && (
									<button
										type="button"
										className={styles.floatingActions__clear}
										onClick={closeSearch}
										aria-label="Очистить поиск"
									>
										<X size={18} strokeWidth={1.8} />
									</button>
								)}
							</div>
							{query && (
								<div className={styles.floatingActions__results}>
									<SearchPopup
										query={query}
										results={results}
										loading={loading}
										onLinkClick={closeSearch}
									/>
								</div>
							)}
						</div>
					)}

					<button
						type="button"
						className={`${styles.floatingActions__button} ${searchOpen ? styles.floatingActions__button_active : ""}`}
						onClick={() => setSearchOpen((value) => !value)}
						aria-label="Поиск"
					>
						<Search size={24} strokeWidth={1.8} />
					</button>
				</div>

				<button
					type="button"
					className={styles.floatingActions__button}
					onClick={() => setCartOpen(true)}
					aria-label="Корзина"
				>
					<ShoppingBasket size={24} strokeWidth={1.8} />
				</button>
			</div>

			{cartOpen && <Cart onClose={() => setCartOpen(false)} />}
		</>
	);
}
