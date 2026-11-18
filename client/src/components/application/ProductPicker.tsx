import type { ProductSummary } from "../../types";

interface ProductPickerProps {
  products: ProductSummary[];
  selected: string | null;
  onSelect: (code: string) => void;
}

/** Product choice as large radio cards. */
export default function ProductPicker({ products, selected, onSelect }: ProductPickerProps) {
  return (
    <fieldset>
      <legend className="mb-3 text-sm font-semibold text-charcoal">Choose a product</legend>
      <div className="grid gap-3 sm:grid-cols-3">
        {products.map((p) => (
          <label
            key={p.code}
            className="flex cursor-pointer flex-col rounded-2xl border border-line bg-white p-4 shadow-sm transition hover:border-primary has-[:checked]:border-primary has-[:checked]:ring-2 has-[:checked]:ring-primary/30 has-[:focus-visible]:ring-4 has-[:focus-visible]:ring-primary/30"
          >
            <span className="flex items-center gap-2">
              <input
                type="radio"
                name="product"
                value={p.code}
                checked={selected === p.code}
                onChange={() => onSelect(p.code)}
                className="h-4 w-4 accent-primary focus:outline-none"
              />
              <span className="font-semibold text-charcoal">{p.name}</span>
            </span>
            {p.description && <span className="mt-1.5 text-sm text-charcoal/70">{p.description}</span>}
            <span className="mt-2 text-xs text-charcoal/50">
              {p.loan_field_count > 0 && `${p.loan_field_count} loan details · `}
              {p.document_count} documents
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
