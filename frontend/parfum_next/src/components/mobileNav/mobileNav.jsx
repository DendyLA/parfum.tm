'use client';
import { useState, useEffect } from "react";
import { Home, ShoppingBasket, Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import styles from "./MobileNav.module.scss";
import CategoryMenu from "../CategoryMenu/CategoryMenu";
import Cart from "../Cart/Cart";

export default function MobileNav() {
  const pathname = usePathname();
  const [showCart, setShowCart] = useState(false);
  const [showCategories, setShowCategories] = useState(false);

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth > 767) {
        setShowCart(false);
        setShowCategories(false);
      }
    };
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  const handleHomeClick = (e) => {
    const isHome = pathname === "/" || pathname.match(/^\/[a-z]{2}$/);
    if (isHome) {
      e.preventDefault();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const toggleCart = () => {
    setShowCart(prev => !prev);
    setShowCategories(false); // закрываем категории
  };

  const toggleCategories = () => {
    setShowCategories(prev => !prev);
    setShowCart(false); // закрываем корзину
  };

  return (
    <>
      <div className={styles.mobileNav}>
        <Link
          href="/"
          className={styles.navButton}
          onClick={handleHomeClick}
        >
          <Home size={24} />
        </Link>
        <button
          className={`${styles.navButton} ${showCategories ? styles.active : ''}`}
          onClick={toggleCategories}
        >
          <Menu size={24} />
        </button>
        <button
          className={`${styles.navButton} ${showCart ? styles.active : ''}`}
          onClick={toggleCart}
        >
          <ShoppingBasket size={24} />
        </button>
      </div>

      {showCategories && (
        <CategoryMenu
          isOpen={showCategories}
          onClose={() => setShowCategories(false)}
          showBrands={false}
        />
      )}

      {showCart && <Cart onClose={() => setShowCart(false)} />}
    </>
  );
}