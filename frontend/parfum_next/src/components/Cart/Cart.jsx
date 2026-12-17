'use client';

import React, { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { X, Trash2, Plus, Minus } from "lucide-react";
import styles from './Cart.module.scss';
import { getCart, removeFromCart, saveCart, updateQuantity } from "@/lib/addToCart";
import { checkCartAvailability } from "@/lib/endpoints";

import { useLocale } from "@/context/LocaleContext";
import { useMessages } from "@/hooks/useMessages";

export default function Cart({ onClose }) {
  const { locale } = useLocale();
  const messages = useMessages("cart", locale);

  const [cart, setCart] = useState([]);
  const [availability, setAvailability] = useState({});
  const [checking, setChecking] = useState(true);
  const [checkError, setCheckError] = useState(false);
  const [checkAttempt, setCheckAttempt] = useState(0);
  const titleId = useId();
  const dialogRef = useRef(null);
  const closeRef = useRef(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    const previousFocus = document.activeElement;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current?.();
        return;
      }
      if (event.key !== "Tab" || !dialogRef.current) return;

      const focusable = Array.from(dialogRef.current.querySelectorAll(
        'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
      ));
      if (!focusable.length) {
        event.preventDefault();
        dialogRef.current.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialogRef.current.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !dialogRef.current.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      previousFocus?.focus?.();
    };
  }, []);

  // Загружаем корзину и подставляем имя и категорию по текущему языку
  useEffect(() => {
    const storedCart = getCart().map(item => ({
      ...item,
      name: item.translations?.[locale]?.name || "", // если перевода нет — пусто
      category_name: item.category?.translations?.[locale]?.name || item.category_name || ""
    }));
    setCart(storedCart);
  }, [locale]);

  useEffect(() => {
    if (!cart.length) {
      setChecking(false);
      setAvailability({});
      return;
    }

    let cancelled = false;
    setChecking(true);
    setCheckError(false);
    checkCartAvailability(cart)
      .then(({ items = [] }) => {
        if (cancelled) return;
        if (items.length !== cart.length) throw new Error("Incomplete cart availability response");
        setAvailability(Object.fromEntries(cart.map((item, index) => [item._key, items[index]])));
        const refreshedCart = cart.map((item, index) => {
          const currentPrice = items[index]?.price;
          return currentPrice !== null && currentPrice !== undefined &&
            Number(currentPrice) !== Number(item.price)
            ? { ...item, price: currentPrice }
            : item;
        });
        if (refreshedCart.some((item, index) => item !== cart[index])) {
          saveCart(refreshedCart);
          setCart(refreshedCart);
        }
      })
      .catch((error) => {
        if (cancelled) return;
        console.error("Ошибка проверки корзины:", error);
        setCheckError(true);
        setAvailability({});
      })
      .finally(() => {
        if (!cancelled) setChecking(false);
      });

    return () => { cancelled = true; };
  }, [cart, checkAttempt]);

  const handleUpdateQuantity = (item, newQty) => {
    if (newQty < 1) return;
    const updated = updateQuantity(item._key, newQty);
    setCart(updated.map(i => ({
      ...i,
      name: i.translations?.[locale]?.name || "",
      category_name: i.category?.translations?.[locale]?.name || i.category_name || ""
    })));
  };

  const handleRemove = (item) => {
    const updated = removeFromCart(item._key);
    setCart(updated.map(i => ({
      ...i,
      name: i.translations?.[locale]?.name || "",
      category_name: i.category?.translations?.[locale]?.name || i.category_name || ""
    })));
  };

  const totalPrice = cart.reduce((sum, item) => {
    const price = parseFloat(availability[item._key]?.price ?? item.price) || 0;
    return sum + price * item.quantity;
  }, 0);
  const canCheckout = cart.length > 0 && !checking && !checkError &&
    cart.every(item => availability[item._key]?.available === true);

  const availabilityMessage = (status) => {
    if (!status || status.available) return null;
    if (status.reason === "insufficient_stock") {
      return `${messages.insufficientStock}: ${status.available_quantity}`;
    }
    if (status.reason === "variation_unavailable") return messages.variationUnavailable;
    return messages.outOfStock;
  };

  const handleBackgroundClick = (e) => {
    if (e.target === e.currentTarget) onClose();
  };

  return (
    <div className={styles.cart} onClick={handleBackgroundClick}>
      <div className={styles.cart__wrapper} role="dialog" aria-modal="true" aria-labelledby={titleId} ref={dialogRef} tabIndex={-1}>
        <div className={styles.cart__top}>
          <h4 className={styles.cart__title} id={titleId}>{messages.title}</h4>
          <button type="button" className={styles.cart__close} onClick={onClose} ref={closeRef} aria-label={messages.close}>
            <X />
          </button>
        </div>

        {cart.length === 0 ? (
          <p className={styles.cart__empty}>{messages.empty}</p>
        ) : (
          <div className={styles.cart__bottom}>
            <ul className={styles.cart__list}>
              {cart.map(item => (
                <li key={item._key} className={styles.cart__item}>
                  <div className={styles.cart__image}>
                    <Image
                      src={item.image || "/placeholder.png"}
                      alt={item.name || ""}
                      width={100}
                      height={100}
                    />
                  </div>

                  <div className={styles.cart__info}>
                    <h5 className={styles.cart__name}>{item.name || messages.noName || ''}</h5>

                    {item.variation_label && (
                      <div className={styles.variations__item}>
                        {item.variation_color && (
                          <div
                            className={styles.variations__color}
                            style={{ backgroundColor: item.variation_color }}
                          />
                        )}
                        <span>{item.variation_label}</span>
                      </div>
                    )}

                    <div className={styles.cart__category}>
                      {item.category?.translations?.[locale]?.name || messages.noCategory || ''}
                    </div>
                    {availabilityMessage(availability[item._key]) && (
                      <p className={styles.cart__unavailable} role="status">
                        {availabilityMessage(availability[item._key])}
                      </p>
                    )}
                  </div>

                  <div className={styles.cart__count}>
                    <button onClick={() => handleUpdateQuantity(item, item.quantity - 1)}>
                      <Minus size={16} />
                    </button>
                    <span>{item.quantity}</span>
                    <button onClick={() => handleUpdateQuantity(item, item.quantity + 1)}>
                      <Plus size={16} />
                    </button>
                  </div>

                  <div className={styles.cart__right}>
                    <div className={styles.cart__price}>
                      <span>{availability[item._key]?.price ?? item.price} {messages.currency}</span>
                    </div>
                    <button
                      className={styles.cart__delete}
                      onClick={() => handleRemove(item)}
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </li>
              ))}
            </ul>

            <div className={styles.cart__all}>
              <div className={styles.cart__total}>
                {messages.total}: <strong>{totalPrice.toFixed(2)} {messages.currency}</strong>
              </div>

              {checking && <p className={styles.cart__notice}>{messages.checking}</p>}
              {checkError && (
                <button type="button" className={styles.cart__retry} onClick={() => setCheckAttempt(value => value + 1)}>
                  {messages.checkFailed}
                </button>
              )}
              {!checking && !checkError && !canCheckout && (
                <p className={styles.cart__notice}>{messages.removeUnavailable}</p>
              )}
              {canCheckout ? (
                <Link href={`/${locale}/order`} className={styles.cart__submit} onClick={onClose}>
                  {messages.checkout}
                </Link>
              ) : (
                <button type="button" className={styles.cart__submit} disabled>
                  {messages.checkout}
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
