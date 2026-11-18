import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { getProduct, listProducts } from "../../api";
import ApplicationWizard from "../../components/application/ApplicationWizard";
import ProductPicker from "../../components/application/ProductPicker";
import PageHeader from "../../components/ui/PageHeader";
import type { FieldValue, Product, ProductSummary } from "../../types";

type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: T };

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

function Notice({ children, onRetry }: { children: string; onRetry?: () => void }) {
  return (
    <p role={onRetry ? "alert" : "status"} className="rounded-xl border border-line bg-white px-4 py-3 text-sm text-charcoal/70">
      {children}{" "}
      {onRetry && (
        <button type="button" onClick={onRetry} className="font-semibold text-primary underline hover:text-deep">
          Retry
        </button>
      )}
    </p>
  );
}

/** New Application: a five-tab flow from product choice to eligibility and submission. */
export default function NewApplication() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("product"); // in the URL, so a refresh keeps the choice
  const [list, setList] = useState<Load<ProductSummary[]>>({ state: "loading" });
  const [details, setDetails] = useState<Record<string, Load<Product>>>({}); // fetched once per product
  const [values, setValues] = useState<Record<string, Record<string, FieldValue>>>({}); // per product
  const [run, setRun] = useState(0); // bumped to start a new application after submitting

  const loadList = useCallback(() => {
    setList({ state: "loading" });
    listProducts()
      .then((data) => setList({ state: "ready", data }))
      .catch((err) => setList({ state: "error", message: errorText(err, "Could not load products.") }));
  }, []);

  const loadProduct = useCallback((code: string) => {
    setDetails((d) => ({ ...d, [code]: { state: "loading" } }));
    getProduct(code)
      .then((data) => setDetails((d) => ({ ...d, [code]: { state: "ready", data } })))
      .catch((err) => setDetails((d) => ({ ...d, [code]: { state: "error", message: errorText(err, "Could not load this product.") } })));
  }, []);

  useEffect(loadList, [loadList]);

  // Fetch the selected product's documents the first time it is chosen.
  useEffect(() => {
    if (selected && !details[selected]) loadProduct(selected);
  }, [selected, details, loadProduct]);

  const detail = selected ? details[selected] : undefined;
  const product = detail?.state === "ready" ? detail.data : null;

  const productStep = (
    <>
      {list.state === "loading" && <Notice>Loading products...</Notice>}
      {list.state === "error" && <Notice onRetry={loadList}>{list.message}</Notice>}
      {list.state === "ready" &&
        (list.data.length ? (
          <ProductPicker
            products={list.data}
            selected={selected}
            onSelect={(code) => setParams({ product: code }, { replace: true })}
          />
        ) : (
          <Notice>No products are set up yet.</Notice>
        ))}
      {selected && detail?.state === "loading" && <Notice>Loading the product's checklist...</Notice>}
      {selected && detail?.state === "error" && <Notice onRetry={() => loadProduct(selected)}>{detail.message}</Notice>}
    </>
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title="New Application"
        subtitle="Choose the product, enter the loan details, upload and process the documents, then check eligibility."
      />
      <ApplicationWizard
        key={run} // a new application starts from a fresh first tab
        onStartNew={() => {
          if (selected) setValues((v) => ({ ...v, [selected]: {} }));
          setParams({}, { replace: true });
          setRun((n) => n + 1);
        }}
        productStep={productStep}
        product={product}
        values={(selected && values[selected]) || {}} // entered values are kept per product
        onChange={(key, value) => selected && setValues((v) => ({ ...v, [selected]: { ...v[selected], [key]: value } }))}
      />
    </div>
  );
}
