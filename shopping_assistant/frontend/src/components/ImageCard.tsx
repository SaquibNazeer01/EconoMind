import { ImageCard as ImageCardType } from "../types";

interface Props {
  card?: ImageCardType;
}

export function ImageCard({ card }: Props) {
  if (!card) {
    return null;
  }
  return (
    <section className="image-card">
      <h3>AI Product Card</h3>
      <img src={`data:image/png;base64,${card.image_base64}`} alt={card.prompt} />
      <small>{card.attribution}</small>
    </section>
  );
}
