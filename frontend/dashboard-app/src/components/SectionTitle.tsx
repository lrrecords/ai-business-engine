type Props = {
  title: string
  subtitle: string
}

export function SectionTitle({ title, subtitle }: Props) {
  return (
    <section className="panel section-title">
      <h2>{title}</h2>
      <p>{subtitle}</p>
    </section>
  )
}
