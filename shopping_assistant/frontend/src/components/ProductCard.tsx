import { ProductSummary } from "../types";

interface Props {
  product: ProductSummary;
}

export function ProductCard({ product }: Props) {
  return (
    <article className="product-card">
      {product.thumbnail && <img src={product.thumbnail} alt={product.title} loading="lazy" />}
      <div>
        <h4>{product.title}</h4>
        <p className="price">{product.price_text}</p>
        <p className="rating">
          ⭐ {product.rating ?? "--"} ({product.reviews_count ?? 0} reviews)
        </p>
        {product.seller && <p className="seller">Sold by {product.seller}</p>}
        <footer>
          <span>{product.source}</span>
          {product.link && (
            <a href={product.link} target="_blank" rel="noreferrer">
              View
            </a>
          )}
        </footer>
      </div>
    </article>
  );
}
