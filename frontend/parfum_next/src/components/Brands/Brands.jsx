'use client';
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { X } from "lucide-react";
import { getCompanies } from "@/lib/endpoints";
import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";
import styles from './Brands.module.scss';

export default function Brands({ onClose }) {
    const [companies, setCompanies] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const { locale } = useLocale();
    const messages = useMessages("brands", locale);
    const withLocale = (path) => `/${locale}${path}`;

    useEffect(() => {
        let cancelled = false;

        async function fetchCompanies() {
            try {
                setLoading(true);
                setError("");
                let all = [];
                let page = 1;
                while (true) {
                    const data = await getCompanies({ page, pageSize: 50 });
                    const items = Array.isArray(data) ? data : [];
                    if (items.length === 0) break;
                    all = [...all, ...items];
                    if (items.length < 50) break;
                    page++;
                }
                if (!cancelled) {
                    setCompanies(all.filter((company) => company?.slug));
                }
            } catch (err) {
                console.error("Ошибка загрузки брендов:", err);
                if (!cancelled) {
                    setError("Не удалось загрузить бренды");
                    setCompanies([]);
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        }
        fetchCompanies();

        return () => {
            cancelled = true;
        };
    }, []);

    const grouped = {};
    companies.forEach((c) => {
        const name = c.name || "";
        const firstLetter = name[0]?.toUpperCase();
        if (firstLetter?.match(/[A-Z]/)) {
            if (!grouped[firstLetter]) grouped[firstLetter] = [];
            grouped[firstLetter].push(c);
        } else if (firstLetter?.match(/[А-ЯЁ]/)) {
            if (!grouped[firstLetter]) grouped[firstLetter] = [];
            grouped[firstLetter].push(c);
        } else {
            if (!grouped["#"]) grouped["#"] = [];
            grouped["#"].push(c);
        }
    });

    const letters = Object.keys(grouped).sort((a, b) => {
        if (a === "#") return 1;
        if (b === "#") return -1;
        const isLatinA = /[A-Z]/.test(a);
        const isLatinB = /[A-Z]/.test(b);
        if (isLatinA && !isLatinB) return -1;
        if (!isLatinA && isLatinB) return 1;
        return a.localeCompare(b, isLatinA ? 'en' : 'ru');
    });

    return (
        <div className={styles.brands} onClick={onClose}>
            <div className={styles.brands__wrapper} onClick={(e) => e.stopPropagation()}>
                <div className={styles.brands__top}>
                    <div className={`${styles.brands__title} title`}>
                        {messages.title}
                    </div>
                    <div className={styles.brands__close} onClick={onClose}>
                        <X width={30} height={30} />
                    </div>
                </div>
                <div className={styles.brands__content}>
                    {loading && <p>Загрузка...</p>}
                    {!loading && error && <p>{error}</p>}
                    {!loading && !error && letters.length === 0 && <p>Бренды не найдены</p>}
                    {letters.map((letter) => (
                        <div key={letter} className={styles.brands__item}>
                            <div className={styles.brands__letter}>{letter}</div>
                            <ul className={styles.brands__list}>
                                {grouped[letter].map((c) => (
                                    <li key={c.id}>
                                        <Link
                                            href={withLocale(`/brands/${c.slug}`)}
                                            onClick={onClose}
                                        >
                                            {c.name}
                                        </Link>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}
