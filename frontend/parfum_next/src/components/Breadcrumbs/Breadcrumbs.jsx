// components/Breadcrumbs.jsx
'use client';

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useLocale } from "@/context/LocaleContext";
import { useNavigationHistory } from "@/context/NavigationHistoryContext";
import styles from "./Breadcrumbs.module.scss";

export default function Breadcrumbs({ items }) {
	const { locale } = useLocale();
	const { canGoBack, goBack } = useNavigationHistory();
	const backLabel = locale === "tk" ? "Yza" : "\u041d\u0430\u0437\u0430\u0434";

	if (!items || items.length === 0) return null;

	return (
		<nav className={styles.breadcrumbs} aria-label="breadcrumb">
			<div className={styles.breadcrumbs__inner}>
				{canGoBack && (
					<button
						type="button"
						className={styles.backButton}
						onClick={goBack}
						aria-label={backLabel}
					>
						<ArrowLeft size={18} strokeWidth={1.8} />
						<span>{backLabel}</span>
					</button>
				)}

				<ol>
					{items.map((item, index) => (
						<li key={index}>
							{item.href ? (
								<Link href={item.href}>{item.name}</Link>
							) : (
								<span>{item.name}</span>
							)}
							{index < items.length - 1 && <span className={styles.separator}> / </span>}
						</li>
					))}
				</ol>
			</div>
		</nav>
	);
}
