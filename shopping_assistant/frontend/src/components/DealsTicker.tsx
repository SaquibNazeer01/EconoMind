import { DealItem } from "../types";

interface Props {
  deals: DealItem[];
}

export function DealsTicker({ deals }: Props) {
  if (!deals.length) {
    return null;
  }
  return (
    <section className="deals">
      <h3>Trending Deals</h3>
      <ul>
        {deals.map((deal) => (
          <li key={deal.title}>
            <div>
              <strong>{deal.title}</strong>
              {deal.description && <p>{deal.description}</p>}
            </div>
            <div>
              <span>{deal.source}</span>
              {deal.link && (
                <a href={deal.link} target="_blank" rel="noreferrer">
                  View
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
