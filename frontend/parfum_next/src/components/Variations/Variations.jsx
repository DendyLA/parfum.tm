'use client';

import * as React from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Check, ChevronLeft, ChevronRight } from "lucide-react";

import styles from "./Variations.module.scss";

import { useMessages } from "@/hooks/useMessages";
import { useLocale } from "@/context/LocaleContext";

function getContrastColor(hex = "") {
    const normalized = hex.replace("#", "");
    if (normalized.length !== 6) return "#212121";

    const r = parseInt(normalized.slice(0, 2), 16);
    const g = parseInt(normalized.slice(2, 4), 16);
    const b = parseInt(normalized.slice(4, 6), 16);
    const brightness = (r * 299 + g * 587 + b * 114) / 1000;

    return brightness > 155 ? "#212121" : "#ffffff";
}

function isColorVariation(variation) {
    return Boolean(variation?.color_hex);
}

export default function Variations({ variations = [], selected, onSelect }) {
    const { locale } = useLocale();
    const t = useMessages("variations", locale);
    const listRef = useRef(null);
    const [canScrollLeft, setCanScrollLeft] = useState(false);
    const [canScrollRight, setCanScrollRight] = useState(false);

    const activeId = selected?.id ?? null;
    const activeVariation = useMemo(
        () => variations.find((variation) => variation.id === activeId),
        [variations, activeId]
    );
    const colorVariations = variations.filter(isColorVariation);
    const textVariations = variations.filter((variation) => !isColorVariation(variation));

    const updateScrollState = () => {
        const node = listRef.current;
        if (!node) return;

        setCanScrollLeft(node.scrollLeft > 4);
        setCanScrollRight(node.scrollLeft + node.clientWidth < node.scrollWidth - 4);
    };

    useEffect(() => {
        updateScrollState();

        const node = listRef.current;
        if (!node) return;

        node.addEventListener("scroll", updateScrollState, { passive: true });
        window.addEventListener("resize", updateScrollState);

        return () => {
            node.removeEventListener("scroll", updateScrollState);
            window.removeEventListener("resize", updateScrollState);
        };
    }, [variations.length]);

    if (!variations || !variations.length) return null;

    const handleSelect = (variation) => {
        if (onSelect) onSelect(variation);
    };

    const scrollList = (direction) => {
        const node = listRef.current;
        if (!node) return;

        node.scrollBy({
            left: direction * Math.round(node.clientWidth * 0.75),
            behavior: "smooth",
        });
    };

    return (
        <section className={styles.variations} aria-label={t.selectOption}>
            <div className={styles.variations__top}>
                <div className={styles.variations__title}>{t.selectOption}</div>
                {activeVariation && (
                    <div className={styles.variations__selected}>{activeVariation.value}</div>
                )}
            </div>

            {colorVariations.length > 0 && <div className={styles.variations__scroller}>
                {canScrollLeft && (
                    <button
                        className={`${styles.variations__arrow} ${styles.variations__arrow_left}`}
                        type="button"
                        onClick={() => scrollList(-1)}
                        aria-label="Предыдущие варианты"
                    >
                        <ChevronLeft size={18} strokeWidth={1.8} />
                    </button>
                )}

                <div className={styles.variations__list} ref={listRef}>
                    {colorVariations.map((variation) => {
                        const active = variation.id === activeId;
                        const color = variation.color_hex;

                        return (
                            <button
                                key={variation.id}
                                type="button"
                                className={[
                                    styles.variations__option,
                                    active ? styles.variations__option_active : "",
                                ].filter(Boolean).join(" ")}
                                onClick={() => handleSelect(variation)}
                                aria-pressed={active}
                            >
                                <span
                                    className={styles.variations__color}
                                    style={{
                                        backgroundColor: color,
                                        borderColor: color,
                                        color: getContrastColor(color),
                                    }}
                                >
                                    {variation.value}
                                </span>
                            </button>
                        );
                    })}
                </div>

                {canScrollRight && (
                    <button
                        className={`${styles.variations__arrow} ${styles.variations__arrow_right}`}
                        type="button"
                        onClick={() => scrollList(1)}
                        aria-label="Следующие варианты"
                    >
                        <ChevronRight size={18} strokeWidth={1.8} />
                    </button>
                )}
            </div>}

            {textVariations.length > 0 && (
                <div className={styles.variations__textList}>
                    {textVariations.map((variation) => {
                        const active = variation.id === activeId;
                        return (
                            <button
                                key={variation.id}
                                type="button"
                                className={[
                                    styles.variations__textOption,
                                    String(variation.value || "").length > 24 ? styles.variations__textOption_wide : "",
                                    active ? styles.variations__textOption_active : "",
                                ].filter(Boolean).join(" ")}
                                onClick={() => handleSelect(variation)}
                                aria-pressed={active}
                            >
                                <span className={styles.variations__textLabel}>{variation.value}</span>
                                <span className={styles.variations__indicator} aria-hidden="true">
                                    {active && <Check size={13} strokeWidth={2.5} />}
                                </span>
                            </button>
                        );
                    })}
                </div>
            )}
        </section>
    );
}
