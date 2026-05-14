import { ReviewInsight } from "../types";

interface Props {
  insight?: ReviewInsight;
}

export function ReviewPanel({ insight }: Props) {
  if (!insight) {
    return null;
  }
  return (
    <section className="review-panel">
      <h3>Review Pulse</h3>
      <p>{insight.summary}</p>
      <p className="value">{insight.value_score}</p>
      <div className="pros-cons">
        <div>
          <h4>Pros</h4>
          <ul>
            {insight.pros.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>Cons</h4>
          <ul>
            {insight.cons.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
