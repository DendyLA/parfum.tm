'use client';

import React, { useState, useEffect } from "react";
import Image from "next/image";
import styles from "./ProductDetail.module.scss";
import Breadcrumbs from "../Breadcrumbs/Breadcrumbs";
import { getProductBySlug } from "@/lib/endpoints";
import { addRecentProduct } from "@/lib/recentProducts";
import { cleanHtml } from "@/utils/cleanHtml";
import { addToCart } from "@/lib/addToCart";
import Variations from "../Variations/Variations";
import ProductGallery from "../ProductGallery/ProductGallery";

import { useMessages } from "@/hooks/useMessages";
import { useLocale } from "@/context/LocaleContext";

export default function ProductDetail({ slug, initialProduct = null }) {
  const { locale } = useLocale();
  const t = useMessages("productDetail", locale);
  const [expanded, setExpanded] = useState(false);
  const [product, setProduct] = useState(initialProduct);
  const [loading, setLoading] = useState(!initialProduct);
  const [added, setAdded] = useState(false);
  const [selectedVariation, setSelectedVariation] = useState(null);

  useEffect(() => {
    let cancelled = false;

    if (!slug) {
      setProduct(null);
      setLoading(false);
      return;
    }

    if (initialProduct?.slug === slug) {
      setProduct(initialProduct);
      setLoading(false);
      return;
    }

    setLoading(true);
    getProductBySlug(slug)
      .then(data => {
        if (!cancelled) setProduct(data);
      })
      .catch(error => {
        console.error("Ошибка загрузки товара:", error);
        if (!cancelled) setProduct(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [slug, initialProduct]);

  useEffect(() => {
    setExpanded(false);
    setSelectedVariation(null);
  }, [product?.id]);

  useEffect(() => {
    if (!product) return;
    addRecentProduct(product);
  }, [product]);

  if (loading) return <p>{t.loading}</p>;
  if (!product) return <p>{t.notFound}</p>;

  const variationsArray = Array.isArray(product.variations)
    ? product.variations
        .filter(v => v.is_active)
        .sort((a, b) => {
          const aNumber = Number.parseInt(String(a.value).match(/\d+/)?.[0] ?? "", 10);
          const bNumber = Number.parseInt(String(b.value).match(/\d+/)?.[0] ?? "", 10);

          if (Number.isFinite(aNumber) && Number.isFinite(bNumber) && aNumber !== bNumber) {
            return aNumber - bNumber;
          }

          return String(a.value).localeCompare(String(b.value), locale, {
            numeric: true,
            sensitivity: "base"
          });
        })
    : [];

  const hasVariations = variationsArray.length > 0;
  const disableBuy = hasVariations && !selectedVariation;

  const galleryImages = selectedVariation?.gallery?.length
    ? selectedVariation.gallery.map(g => g.image).filter(Boolean)
    : [
        product.image,
        ...(product.gallery?.map(g => g.image) ?? [])
      ].filter(Boolean); // filter(Boolean) убирает null, undefined, ""

  const breadcrumbItems = [
    { name: "PARFUMTM", href: `/${locale}` },
    {
      name: product.category?.translations?.[locale]?.name || t.noCategory,
      href: product.category ? `/${locale}/categories/${product.category.slug}` : "#"
    },
    { name: product.translations?.[locale]?.name || t.noTitle }
  ];

  const outOfStock = !product.count || product.count < 1;

  const handleAddToCart = () => {
    if (disableBuy || outOfStock) return;

    const variationData = selectedVariation
      ? {
          id: selectedVariation.id,
          type: selectedVariation.variation_type?.code || "",
          value: selectedVariation.value,
          color_hex: selectedVariation.color_hex
        }
      : null;

    addToCart({
      ...product,
      selectedVariation: variationData
    }, locale);

    setAdded(true);
    setTimeout(() => setAdded(false), 1500);
  };

  return (
    <div className={styles.product}>
      <Breadcrumbs items={breadcrumbItems} />

      <div className={styles.product__wrapper}>
        <div className={styles.product__info}>
          <div className={styles.product__hit}>{t.bestChoice}</div>

          <div className={styles.product__name}>
            {product.translations?.[locale]?.name || t.noTitle}
          </div>

          <div className={styles.product__category}>
            {product.category?.translations?.[locale]?.name || t.noCategory}
          </div>

		   <div className={styles.product__code}>
            {t.barcode}: {product.barcode || t.noBarcode}
          </div>
        </div>

        <div className={styles.product__gallery}>
          <ProductGallery images={galleryImages} />
        </div>

        <div className={styles.product__order}>
          <div className={styles.price}>
            {product.discount_price ? (
              <>
                <div className={styles.price__new}>
                  {product.discount_price} {t.currency}
                </div>
                <div className={styles.price__old}>
                  {product.price} {t.currency}
                </div>
              </>
            ) : (
              <div className={styles.price__static}>
                {product.price} {t.currency}
              </div>
            )}
          </div>

          {hasVariations && !outOfStock && (
            <Variations
              variations={variationsArray}
              selected={selectedVariation}
              onSelect={setSelectedVariation}
            />
          )}

          <button
            type="button"
            className={styles.product__btn}
            disabled={disableBuy || outOfStock}
            onClick={handleAddToCart}
          >
            {outOfStock
              ? t.outOfStock
              : added
                ? t.added
                : t.addToCart}
          </button>

          {disableBuy && !outOfStock && (
            <span className={styles.extra}>{t.chooseVariation}</span>
          )}

          {!outOfStock && (
            <div className={styles.product__available}>
              {t.inStock}
            </div>
          )}
        </div>
      </div>

      {product.translations?.[locale]?.description && (
  <div className={styles.product__about}>
    <div className={styles.product__descr}>{t.description}</div>

    <div className={styles.product__content}>
      <div
        className={`${styles.product__text} ${expanded ? styles.expanded : ''}`}
        dangerouslySetInnerHTML={{
          __html: cleanHtml(product.translations[locale].description)
        }}
      />

      <div
        className={styles.product__more}
        onClick={() => setExpanded(prev => !prev)}
      >
        {expanded ? t.hide || "Скрыть" : t.readMore || "Читать далее"}
      </div>
    </div>
  </div>
)}
    </div>
  );
}
