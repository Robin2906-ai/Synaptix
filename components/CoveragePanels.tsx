import { CoverageRow } from "./SignalAtlas";

type Count = [name: string, stories: number];

export default function CoveragePanels({ topics, companies, onTopic, onCompany }: {
  topics: Count[]; companies: Count[];
  onTopic: (name: string) => void; onCompany: (name: string) => void;
}) {
  return (
    <>
      <section className="rail-card">
        <div className="section-heading">
          <h2>Top covered topics</h2>
        </div>

        {topics.slice(0, 5).map(([name, count]) => (
          <CoverageRow key={name} name={name} count={count} maximum={topics[0]?.[1] ?? 1}
            onSelect={() => onTopic(name)} />
        ))}
      </section>

      <section className="rail-card company-coverage">
        <div className="section-heading">
          <h2>Featured companies</h2>
        </div>

        {companies.slice(0, 5).map(([name, count]) => (
          <CoverageRow key={name} name={name} count={count} maximum={companies[0]?.[1] ?? 1}
            onSelect={() => onCompany(name)} />
        ))}
      </section>
    </>
  );
}
