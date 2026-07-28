type Props = {
  title: string
  description: string
}

export function SimplePlaceholderPage({ title, description }: Props) {
  return (
    <main className="dashboard route-page">
      <section className="panel section-title">
        <h2>{title}</h2>
        <p>{description}</p>
      </section>
      <section className="panel">
        <h3>Coming Next</h3>
        <p className="mini-note">
          This page shell is ready for route-specific widgets and API bindings.
        </p>
      </section>
    </main>
  )
}
