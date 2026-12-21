import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import {
  MapPinIcon,
  ShieldCheckIcon,
  StarIcon,
} from "../../components/common/Icons";
import {
  EmptyState,
  ErrorState,
  PaginationBar,
  SkeletonCards,
} from "../../components/common/StateBlocks";
import { customerService } from "../../services/customerService";
import { formatCurrency } from "../../utils/formatters";
import { getVendorImageSrc, handleMediaError } from "../../utils/media";

const INITIAL_FILTERS = {
  search: "",
  category_id: "",
  location: "",
  min_price: "",
  max_price: "",
  min_rating: "",
  available_date: "",
  sort_by: "trust_desc",
};

function VendorCard({ vendor }) {
  const priceLabel =
    vendor.min_price !== null
      ? vendor.min_price === vendor.max_price
        ? formatCurrency(vendor.min_price)
        : `From ${formatCurrency(vendor.min_price)}`
      : "Pricing on request";

  const categoryLabel = vendor.category?.name || vendor.primary_category || "General";

  return (
    <article className="card card-interactive vendor-card">
      <div className="vendor-card-media">
        <img
          src={getVendorImageSrc(vendor.cover_image_url, categoryLabel)}
          alt={vendor.business_name}
          onError={(e) => handleMediaError(e, categoryLabel)}
        />
        {vendor.trust_score !== null && vendor.trust_score !== undefined && (
          <span className="vendor-trust-pill" title="TAG-VB Multidimensional Trust Score">
            <ShieldCheckIcon size={13} /> Trust {Number(vendor.trust_score).toFixed(2)}
          </span>
        )}
      </div>

      <div className="vendor-card-body">
        <div className="inline-actions" style={{ justifyContent: "space-between" }}>
          <span className="badge badge-role">
            {vendor.category?.name || vendor.primary_category || "General"}
          </span>
          <span
            className="muted-text"
            style={{ fontSize: "0.8rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}
          >
            {vendor.total_reviews > 0 ? (
              <>
                <span style={{ color: "#d97706", display: "inline-flex" }}>
                  <StarIcon size={14} />
                </span>
                <strong style={{ color: "var(--text-primary)" }}>
                  {Number(vendor.average_rating).toFixed(1)}
                </strong>
                <span>({vendor.total_reviews})</span>
              </>
            ) : (
              "No reviews yet"
            )}
          </span>
        </div>

        <h3 style={{ margin: "0.15rem 0 0", fontSize: "1.08rem" }}>{vendor.business_name}</h3>
        <p
          className="muted-text"
          style={{ margin: 0, display: "inline-flex", alignItems: "center", gap: "0.3rem" }}
        >
          <MapPinIcon size={14} />
          {[vendor.city, vendor.state].filter(Boolean).join(", ") || "Location not specified"}
        </p>

        {vendor.business_description && (
          <p
            className="muted-text"
            style={{
              margin: "0.15rem 0",
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {vendor.business_description}
          </p>
        )}

        <div className="chip-list">
          <span className="chip">{vendor.services_count} services</span>
          <span className="chip">{vendor.packages_count} packages</span>
          <span className="chip">{vendor.available_dates_count} open dates</span>
        </div>

        <div className="vendor-card-footer">
          <div>
            <div style={{ fontSize: "0.7rem", color: "var(--text-muted)", textTransform: "uppercase", fontWeight: 700 }}>
              Starting Price
            </div>
            <strong className="tabular-nums" style={{ fontSize: "0.96rem" }}>
              {priceLabel}
            </strong>
          </div>
          <Link to={`/customer/vendors/${vendor.id}`} className="btn btn-primary btn-sm">
            View &amp; Book
          </Link>
        </div>
      </div>
    </article>
  );
}

export default function CustomerExploreVendorsPage() {
  const [categories, setCategories] = useState([]);
  const [filters, setFilters] = useState(INITIAL_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(INITIAL_FILTERS);
  const [page, setPage] = useState(1);
  const [groupByCategory, setGroupByCategory] = useState(false);

  const [result, setResult] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    customerService
      .getCategories()
      .then(setCategories)
      .catch(() => {});
  }, []);

  const fetchVendors = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      customerService
        .getCategories()
        .then(setCategories)
        .catch(() => {});

      if (groupByCategory) {
        const firstPage = await customerService.listVendors({
          ...appliedFilters,
          page: 1,
          page_size: 50,
        });
        let allItems = [...(firstPage.items || [])];
        if ((firstPage.total_pages || 1) > 1) {
          const rest = await Promise.all(
            Array.from({ length: firstPage.total_pages - 1 }, (_, i) =>
              customerService.listVendors({
                ...appliedFilters,
                page: i + 2,
                page_size: 50,
              })
            )
          );
          for (const p of rest) {
            allItems = allItems.concat(p.items || []);
          }
        }
        setResult({
          ...firstPage,
          items: allItems,
          page: 1,
          total_pages: 1,
        });
      } else {
        const data = await customerService.listVendors({
          ...appliedFilters,
          page,
          page_size: 12,
        });
        setResult(data);
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to load vendors."));
    } finally {
      setLoading(false);
    }
  }, [appliedFilters, page, groupByCategory]);

  useEffect(() => {
    fetchVendors();
  }, [fetchVendors]);

  const handleFilterChange = (e) => {
    const { name, value } = e.target;
    setFilters((prev) => ({ ...prev, [name]: value }));
  };

  const handleSortChange = (e) => {
    const sort_by = e.target.value;
    const next = { ...filters, sort_by };
    setFilters(next);
    setAppliedFilters((prev) => ({ ...prev, sort_by }));
    setPage(1);
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    setAppliedFilters(filters);
  };

  const handleCategorySelect = (categoryId) => {
    const updated = { ...filters, category_id: categoryId };
    setFilters(updated);
    setAppliedFilters(updated);
    setPage(1);
  };

  const handleReset = () => {
    setFilters(INITIAL_FILTERS);
    setAppliedFilters(INITIAL_FILTERS);
    setPage(1);
  };

  const groupedVendors = useMemo(() => {
    const groups = new Map();
    for (const v of result.items) {
      const key = v.category?.name || v.primary_category || "Other";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(v);
    }
    return Array.from(groups.entries());
  }, [result.items]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Explore Verified Vendors</h1>
          <p className="page-subtitle">
            Browse admin-approved, active event professionals sorted by trust, rating, or price.
          </p>
        </div>
        <div className="inline-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setPage(1);
              setGroupByCategory((prev) => !prev);
            }}
          >
            {groupByCategory ? "Flat Grid View" : "Group by Category"}
          </button>
          <Link to="/customer/events" className="btn btn-primary">
            Optimize a Bundle
          </Link>
        </div>
      </div>

      {/* Category Navigation Pills */}
      <div className="category-pills" role="navigation" aria-label="Service categories">
        <button
          type="button"
          className={`category-pill ${appliedFilters.category_id === "" ? "active" : ""}`}
          onClick={() => handleCategorySelect("")}
        >
          All Categories
        </button>
        {categories.map((cat) => (
          <button
            key={cat.id}
            type="button"
            className={`category-pill ${appliedFilters.category_id === cat.id ? "active" : ""}`}
            onClick={() => handleCategorySelect(cat.id)}
          >
            {cat.name} (
            {appliedFilters.category_id === cat.id ? result.total : cat.vendor_count})
          </button>
        ))}
      </div>

      {/* Search, Filter & Sort Controls */}
      <section className="card" style={{ marginBottom: "1.5rem" }}>
        <form onSubmit={handleSearchSubmit}>
          <div className="filter-bar">
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-search">
                Search
              </label>
              <input
                id="filter-search"
                name="search"
                className="form-input"
                placeholder="Business, keyword..."
                value={filters.search}
                onChange={handleFilterChange}
              />
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-location">
                Location
              </label>
              <input
                id="filter-location"
                name="location"
                className="form-input"
                placeholder="City or state..."
                value={filters.location}
                onChange={handleFilterChange}
              />
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-min-price">
                Min Price (INR)
              </label>
              <input
                id="filter-min-price"
                name="min_price"
                type="number"
                min={0}
                className="form-input"
                value={filters.min_price}
                onChange={handleFilterChange}
              />
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-max-price">
                Max Price (INR)
              </label>
              <input
                id="filter-max-price"
                name="max_price"
                type="number"
                min={0}
                className="form-input"
                value={filters.max_price}
                onChange={handleFilterChange}
              />
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-date">
                Available Date
              </label>
              <input
                id="filter-date"
                name="available_date"
                type="date"
                className="form-input"
                value={filters.available_date}
                onChange={handleFilterChange}
              />
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="filter-sort">
                Sort By
              </label>
              <select
                id="filter-sort"
                name="sort_by"
                className="form-select"
                value={filters.sort_by}
                onChange={handleSortChange}
              >
                <option value="trust_desc">Highest Trust Score</option>
                <option value="rating_desc">Highest Rating</option>
                <option value="price_asc">Lowest Starting Price</option>
                <option value="price_desc">Highest Starting Price</option>
                <option value="name">Business Name (A–Z)</option>
              </select>
            </div>
          </div>

          <div className="inline-actions" style={{ marginTop: "0.95rem" }}>
            <div style={{ minWidth: "160px" }}>
              <select
                aria-label="Minimum rating"
                name="min_rating"
                className="form-select"
                value={filters.min_rating}
                onChange={handleFilterChange}
              >
                <option value="">Any Rating</option>
                <option value="4">4.0★ and up</option>
                <option value="3">3.0★ and up</option>
                <option value="2">2.0★ and up</option>
              </select>
            </div>
            <button type="submit" className="btn btn-primary">
              Apply Filters
            </button>
            <button type="button" className="btn btn-secondary" onClick={handleReset}>
              Reset
            </button>
            <span className="muted-text" style={{ marginLeft: "auto" }}>
              {result.total} vendor{result.total === 1 ? "" : "s"} found
            </span>
          </div>
        </form>
      </section>

      {loading ? (
        <SkeletonCards count={6} />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchVendors} />
      ) : result.items.length === 0 ? (
        <EmptyState
          title="No Matching Approved Vendors Found"
          description="Try clearing your search filters or check back once vendors are verified by an administrator."
          action={
            <button type="button" className="btn btn-secondary" onClick={handleReset}>
              Reset Filters
            </button>
          }
        />
      ) : groupByCategory ? (
        <div style={{ display: "grid", gap: "1.75rem" }}>
          {groupedVendors.map(([categoryName, vendors]) => (
            <section key={categoryName}>
              <h2 style={{ marginTop: 0, marginBottom: "0.85rem" }}>
                {categoryName} ({vendors.length})
              </h2>
              <div className="grid-3">
                {vendors.map((vendor) => (
                  <VendorCard key={vendor.id} vendor={vendor} />
                ))}
              </div>
            </section>
          ))}
          <PaginationBar
            page={result.page}
            totalPages={result.total_pages}
            total={result.total}
            onPageChange={setPage}
          />
        </div>
      ) : (
        <>
          <div className="grid-3">
            {result.items.map((vendor) => (
              <VendorCard key={vendor.id} vendor={vendor} />
            ))}
          </div>
          <PaginationBar
            page={result.page}
            totalPages={result.total_pages}
            total={result.total}
            onPageChange={setPage}
          />
        </>
      )}
    </div>
  );
}
