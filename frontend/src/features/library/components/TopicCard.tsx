import { Check } from 'lucide-react';
import type { Disease } from '../../../shared/types/index';

export function TopicCard({ disease, open }: { disease: Disease; open: () => void }) {
  return (
    <article className="disease-card">
      <div className="card-body">
        <h3>
          <button className="topic-name-button" onClick={open}>
            {disease.name}
          </button>
        </h3>
        <span className="english-name">{disease.english_name}</span>
        <p>{disease.summary}</p>
        {disease.matched_symptoms ? (
          <div className="matched">
            <Check size={16} aria-hidden="true" />
            <span>Có nhắc tới: {disease.matched_symptoms.join(', ')}</span>
          </div>
        ) : null}
      </div>
    </article>
  );
}
