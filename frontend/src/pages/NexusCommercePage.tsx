import React, { useState, useEffect, useCallback } from 'react';
import { api, getCommerceToken, getStoredCommerceUser, getAuthToken } from '../services/api';
import {
  ShoppingCart,
  CreditCard,
  Plus,
  Minus,
  Trash2,
  AlertTriangle,
  CheckCircle,
  Terminal,
  Zap,
  ShieldAlert,
  RefreshCw,
  Search,
  Package,
  LogIn,
  LogOut,
  UserPlus,
  X,
  Receipt
} from 'lucide-react';

export const NexusCommercePage: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [cartItems, setCartItems] = useState<any[]>([]);
  const [faults, setFaults] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [commerceUser, setCommerceUser] = useState<any>(() => getStoredCommerceUser());

  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [selectedProduct, setSelectedProduct] = useState<any | null>(null);
  const [stockDraft, setStockDraft] = useState<number>(25);

  const [paymentMethod, setPaymentMethod] = useState<string>('credit_card');
  const [shippingAddress, setShippingAddress] = useState<string>('100 Observability Way, Academic Campus');
  const [checkoutStatus, setCheckoutStatus] = useState<any>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isAuthOpen, setIsAuthOpen] = useState<boolean>(false);
  const [authTab, setAuthTab] = useState<'login' | 'register'>('login');
  const [authEmail, setAuthEmail] = useState<string>('');
  const [authPassword, setAuthPassword] = useState<string>('');
  const [authName, setAuthName] = useState<string>('');

  const hasActor = Boolean(getCommerceToken() || getAuthToken());

  const loadAll = useCallback(async () => {
    try {
      const [prods, faultList, live] = await Promise.all([
        api.getCommerceProducts().catch(() => []),
        api.getCommerceFaults().catch(() => []),
        api.getLiveEvents(25).catch(() => []),
      ]);
      setProducts(Array.isArray(prods) ? prods : []);
      setFaults(Array.isArray(faultList) ? faultList : []);
      setLogs(Array.isArray(live) ? live : []);

      if (getCommerceToken() || getAuthToken()) {
        const [cartRes, orderList] = await Promise.all([
          api.getCommerceCart().catch(() => []),
          api.getCommerceOrders().catch(() => []),
        ]);
        const normalizedCart = Array.isArray(cartRes)
          ? cartRes
          : Array.isArray(cartRes?.items)
          ? cartRes.items
          : [];
        setCartItems(normalizedCart);
        setOrders(Array.isArray(orderList) ? orderList : []);
      } else {
        setCartItems([]);
        setOrders([]);
      }
    } catch (err: any) {
      setActionError(err?.message || 'Unable to load NEXUS Commerce storefront');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
    const interval = setInterval(() => {
      api.getLiveEvents(25).then((ev) => setLogs(Array.isArray(ev) ? ev : [])).catch(() => {});
    }, 3500);
    return () => clearInterval(interval);
  }, [loadAll]);

  const categories = ['ALL', ...Array.from(new Set(products.map((p) => p.category || 'Infrastructure')))];
  const filteredProducts = products.filter((p) => {
    const matchesCat = selectedCategory === 'ALL' || (p.category || 'Infrastructure') === selectedCategory;
    const q = searchQuery.trim().toLowerCase();
    const matchesQ =
      !q ||
      String(p.name || '').toLowerCase().includes(q) ||
      String(p.sku || '').toLowerCase().includes(q) ||
      String(p.description || '').toLowerCase().includes(q);
    return matchesCat && matchesQ;
  });

  const subtotal = cartItems.reduce(
    (sum, item) =>
      sum +
      Number(
        item.subtotal ??
          item.total_price ??
          Number(item.price ?? item.unit_price ?? 0) * Number(item.quantity || 1)
      ),
    0
  );
  const totalCount = cartItems.reduce((sum, item) => sum + Number(item.quantity || 0), 0);

  const getFaultKey = (f: any) => String(f?.fault_type || f?.id || f?.name || '');

  const handleCommerceAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setActionSuccess(null);
    try {
      const res =
        authTab === 'login'
          ? await api.commerceLogin(authEmail.trim(), authPassword)
          : await api.commerceRegister(authEmail.trim(), authPassword, authName.trim() || 'Shopper');
      setCommerceUser(res?.user || { email: authEmail.trim() });
      setAuthPassword('');
      setIsAuthOpen(false);
      setActionSuccess(`Signed into Commerce Storefront as ${res?.user?.email || authEmail}`);
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Commerce authentication failed');
    }
  };

  const handleCommerceLogout = async () => {
    await api.commerceLogout();
    setCommerceUser(null);
    setCartItems([]);
    setOrders([]);
    setActionSuccess('Signed out of NEXUS Commerce account.');
  };

  const handleAddToCart = async (productId: string) => {
    setActionError(null);
    setActionSuccess(null);
    try {
      await api.addToCommerceCart(productId, 1);
      await loadAll();
      setActionSuccess('Added item to cart and emitted order-service telemetry.');
    } catch (err: any) {
      setActionError(err?.message || 'Sign in first to mutate shopping cart.');
      if (String(err?.message || '').toLowerCase().includes('sign in') || String(err?.message || '').includes('Authentication')) {
        setIsAuthOpen(true);
      }
    }
  };

  const handleUpdateQty = async (itemId: string, nextQty: number) => {
    setActionError(null);
    try {
      if (nextQty <= 0) {
        await api.removeFromCommerceCart(itemId);
      } else {
        await api.updateCommerceCartItem(itemId, nextQty);
      }
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Failed to update quantity');
    }
  };

  const handleRemoveFromCart = async (itemId: string) => {
    setActionError(null);
    try {
      await api.removeFromCommerceCart(itemId);
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Failed to remove cart item');
    }
  };

  const handleClearCart = async () => {
    setActionError(null);
    try {
      await api.clearCommerceCart();
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Failed to clear cart');
    }
  };

  const handleCheckout = async () => {
    setActionError(null);
    setCheckoutStatus(null);
    try {
      const res = await api.checkoutCommerce(paymentMethod, shippingAddress);
      setCheckoutStatus({
        status: 'CONFIRMED',
        order_id: res?.order_id || res?.order?.id,
        message: `Order ${res?.order_number ? `#${res.order_number} ` : ''}confirmed ($${Number(res?.total_amount ?? res?.order?.total_amount ?? subtotal).toFixed(2)} via ${paymentMethod})`,
      });
      await loadAll();
    } catch (err: any) {
      const msg = err?.message || 'Checkout failed due to injected fault or payment error';
      setCheckoutStatus({ status: 'FAILED', message: msg });
      await loadAll();
    }
  };

  const handleToggleFault = async (fault: any) => {
    const key = getFaultKey(fault);
    if (!key) return;
    setActionError(null);
    try {
      await api.setCommerceFault(key, !fault.active, fault.error_rate ?? 1.0);
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Failed to toggle fault (sign in required)');
    }
  };

  const handleResetFaults = async () => {
    setActionError(null);
    try {
      await api.resetCommerceFaults();
      await loadAll();
      setActionSuccess('All NEXUS Commerce chaos faults restored cleanly.');
    } catch (err: any) {
      setActionError(err?.message || 'Failed to reset faults (sign in required)');
    }
  };

  const handleOpenProductDetail = async (productId: string) => {
    try {
      const detail = await api.getCommerceProduct(productId);
      setSelectedProduct(detail);
      setStockDraft(Number(detail?.stock_quantity ?? 25));
    } catch (err: any) {
      setActionError(err?.message || 'Unable to inspect product');
    }
  };

  const handleSaveStock = async () => {
    if (!selectedProduct) return;
    setActionError(null);
    try {
      await api.updateCommerceInventory(selectedProduct.id, stockDraft);
      setActionSuccess(`Updated ${selectedProduct.sku} stock to ${stockDraft} units.`);
      setSelectedProduct(null);
      await loadAll();
    } catch (err: any) {
      setActionError(err?.message || 'Inventory update failed (sign in required)');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
            <ShoppingCart className="w-5 h-5 text-indigo-400" />
            <span>NEXUS Commerce Live Microservice Storefront</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Interactive cloud storefront emitting structured live telemetry directly into LogCluster&apos;s ingestion buffer.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {commerceUser ? (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-950/40 border border-emerald-500/30 text-xs text-emerald-300">
              <span>{commerceUser.email}</span>
              <button
                type="button"
                onClick={handleCommerceLogout}
                className="text-rose-300 hover:text-rose-200 flex items-center gap-1 ml-1"
                title="Sign out of commerce account"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setIsAuthOpen(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold transition"
            >
              <LogIn className="w-3.5 h-3.5" />
              <span>{hasActor ? 'Switch Shopper Account' : 'Shopper Sign In / Register'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={loadAll}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 hover:bg-slate-800 text-xs text-slate-300"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {actionError && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-800 text-xs text-rose-300 flex items-center justify-between gap-2">
          <span>{actionError}</span>
          <button type="button" onClick={() => setActionError(null)}><X className="w-3.5 h-3.5" /></button>
        </div>
      )}
      {actionSuccess && (
        <div className="p-3 rounded-lg bg-emerald-950/50 border border-emerald-800 text-xs text-emerald-300 flex items-center justify-between gap-2">
          <span>{actionSuccess}</span>
          <button type="button" onClick={() => setActionSuccess(null)}><X className="w-3.5 h-3.5" /></button>
        </div>
      )}

      {/* Chaos Engineering Fault Injection Controls */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            <h2 className="text-sm font-semibold text-slate-100">
              Interactive Chaos Fault Injection Matrix
            </h2>
          </div>
          <button
            type="button"
            onClick={handleResetFaults}
            className="px-3 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold transition"
          >
            Reset All Faults
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {faults.map((f, idx) => {
            const key = getFaultKey(f);
            const label = String(f?.name || key.replace(/_/g, ' '));
            return (
              <button
                type="button"
                key={key || idx}
                onClick={() => handleToggleFault(f)}
                className={`p-3 rounded-xl border text-left transition ${
                  f.active
                    ? 'bg-rose-950/40 border-rose-500/60 text-rose-200'
                    : 'bg-slate-950/60 border-slate-800 text-slate-300 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold truncate">{label}</span>
                  <span
                    className={`text-[10px] px-1.5 py-0.5 rounded font-mono font-bold shrink-0 ${
                      f.active ? 'bg-rose-600 text-white' : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {f.active ? 'ACTIVE' : 'OFF'}
                  </span>
                </div>
                <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">
                  {f.description || 'Simulated microservice fault trigger'}
                </p>
                <div className="text-[10px] text-slate-500 mt-2 font-mono">
                  <Zap className="w-3 h-3 inline mr-1 text-amber-400" />
                  Triggered: {f.triggered_count ?? 0}×
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Storefront Catalog + Cart Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Product Catalog (2 cols) */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search cloud infrastructure SKUs..."
                className="w-full bg-slate-900 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-blue-500"
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {categories.map((cat) => (
                <button
                  type="button"
                  key={cat}
                  onClick={() => setSelectedCategory(cat)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition ${
                    selectedCategory === cat
                      ? 'bg-indigo-600 text-white border-indigo-500'
                      : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          {isLoading ? (
            <div className="py-12 text-center text-xs text-slate-400">Loading NEXUS catalog...</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredProducts.map((p) => (
                <div
                  key={p.id}
                  className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between hover:border-slate-700 transition"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-[10px] uppercase font-semibold text-blue-400 font-mono tracking-wider">
                          {p.sku}
                        </span>
                        <h3 className="text-sm font-bold text-slate-100">{p.name}</h3>
                      </div>
                      <span className="text-base font-extrabold text-emerald-400 shrink-0">
                        ${Number(p.price || 0).toFixed(2)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 leading-relaxed">{p.description}</p>
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span>
                        Stock:{' '}
                        <strong className={p.stock_quantity > 10 ? 'text-slate-300' : 'text-rose-400'}>
                          {p.stock_quantity} units
                        </strong>
                      </span>
                      <button
                        type="button"
                        onClick={() => handleOpenProductDetail(p.id)}
                        className="text-indigo-400 hover:text-indigo-300 flex items-center gap-1"
                      >
                        <Package className="w-3 h-3" />
                        <span>Inspect / Restock</span>
                      </button>
                    </div>
                  </div>

                  <div className="pt-4">
                    <button
                      type="button"
                      onClick={() => handleAddToCart(p.id)}
                      className="w-full flex items-center justify-center gap-2 py-2 px-3 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Add to Operational Cart</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Cart, Checkout & Order History */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-100 tracking-wide uppercase flex items-center gap-2">
              <ShoppingCart className="w-4 h-4 text-emerald-400" />
              Active Cart ({totalCount})
            </h2>
            {cartItems.length > 0 && (
              <button
                type="button"
                onClick={handleClearCart}
                className="text-xs text-rose-400 hover:text-rose-300"
              >
                Clear Cart
              </button>
            )}
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4">
            {cartItems.length > 0 ? (
              <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                {cartItems.map((item: any) => {
                  const itemTitle = item.name || item.product_name || item.sku || 'Infrastructure SKU';
                  const itemPrice = Number(item.price ?? item.unit_price ?? 0);
                  return (
                  <div
                    key={item.id}
                    className="p-3 bg-slate-800/60 border border-slate-700/60 rounded-lg flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-100 truncate">{itemTitle}</div>
                      <div className="text-slate-400 text-[11px]">
                        ${itemPrice.toFixed(2)} each
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        aria-label={`Decrease quantity for ${itemTitle}`}
                        onClick={() => handleUpdateQty(item.id, Number(item.quantity || 1) - 1)}
                        className="p-1 rounded bg-slate-900 border border-slate-700 text-slate-300 hover:text-white"
                      >
                        <Minus className="w-3 h-3" />
                      </button>
                      <span className="font-mono w-5 text-center text-slate-100">{item.quantity}</span>
                      <button
                        type="button"
                        aria-label={`Increase quantity for ${itemTitle}`}
                        onClick={() => handleUpdateQty(item.id, Number(item.quantity || 1) + 1)}
                        className="p-1 rounded bg-slate-900 border border-slate-700 text-slate-300 hover:text-white"
                      >
                        <Plus className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Remove ${itemTitle}`}
                        onClick={() => handleRemoveFromCart(item.id)}
                        className="text-slate-400 hover:text-rose-400 p-1 ml-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  );
                })}
              </div>
            ) : (
              <div className="py-6 text-center text-slate-500 text-xs">
                Your cart is empty. Add items from the catalog to test telemetry ingestion.
              </div>
            )}

            <div className="space-y-2 text-xs border-t border-slate-800 pt-3">
              <div>
                <label className="block text-slate-400 mb-1">Simulated Payment Method</label>
                <select
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none"
                >
                  <option value="credit_card">Simulated Corporate Card (Visa •••• 4242)</option>
                  <option value="invoice_net30">Enterprise PO / Net-30</option>
                  <option value="payment_declined_test">Test Declined Gateway Error</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Deployment / Shipping Region</label>
                <input
                  type="text"
                  value={shippingAddress}
                  onChange={(e) => setShippingAddress(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none"
                />
              </div>
            </div>

            <div className="border-t border-slate-800 pt-3 flex justify-between text-sm font-bold text-slate-100">
              <span>Total Amount</span>
              <span className="text-emerald-400">${subtotal.toFixed(2)}</span>
            </div>

            <button
              type="button"
              onClick={handleCheckout}
              disabled={cartItems.length === 0}
              className={`w-full py-2.5 px-4 rounded-lg text-xs font-bold transition flex items-center justify-center gap-2 ${
                cartItems.length > 0
                  ? 'bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer'
                  : 'bg-slate-800 text-slate-500 cursor-not-allowed'
              }`}
            >
              <CreditCard className="w-4 h-4" />
              <span>Checkout &amp; Process Order</span>
            </button>

            {checkoutStatus && (
              <div
                className={`p-3 rounded-lg text-xs border ${
                  checkoutStatus.status === 'CONFIRMED'
                    ? 'bg-emerald-950/40 border-emerald-500/40 text-emerald-300'
                    : 'bg-rose-950/40 border-rose-500/40 text-rose-300'
                }`}
              >
                <div className="font-bold flex items-center gap-1.5">
                  {checkoutStatus.status === 'CONFIRMED' ? (
                    <CheckCircle className="w-3.5 h-3.5" />
                  ) : (
                    <AlertTriangle className="w-3.5 h-3.5" />
                  )}
                  <span>Order {checkoutStatus.status}</span>
                </div>
                <p className="mt-1 text-[11px] opacity-90">{checkoutStatus.message}</p>
              </div>
            )}
          </div>

          {/* Order History */}
          {orders.length > 0 && (
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
              <h3 className="text-xs font-semibold text-slate-200 flex items-center gap-1.5 uppercase tracking-wide">
                <Receipt className="w-3.5 h-3.5 text-blue-400" />
                Recent Orders ({orders.length})
              </h3>
              <div className="space-y-2 max-h-48 overflow-y-auto text-xs">
                {orders.slice(0, 6).map((o: any) => (
                  <div key={o.id} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-mono text-[11px] text-slate-200 truncate">#{String(o.id).slice(0, 8)}</div>
                      <div className="text-[10px] text-slate-500">{o.status}</div>
                    </div>
                    <span className="font-bold text-emerald-400">${Number(o.total_amount || 0).toFixed(2)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Operational Logs Terminal Output */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-100 tracking-wide uppercase flex items-center gap-2">
            <Terminal className="w-4 h-4 text-blue-400" />
            Live Microservice Telemetry Stream
          </h2>
          <span className="text-xs text-slate-400">Real operational events generated by user interaction</span>
        </div>

        <div className="bg-slate-950 rounded-lg p-3 font-mono text-xs max-h-56 overflow-y-auto space-y-1.5 border border-slate-800">
          {logs && logs.length > 0 ? (
            logs.map((log: any, idx: number) => {
              const isErr = log.level === 'ERROR' || log.level === 'CRITICAL';
              const isWarn = log.level === 'WARN';
              return (
                <div key={idx} className="flex items-start gap-2 leading-relaxed">
                  <span className="text-slate-500 select-none text-[10px] shrink-0">
                    {log.timestamp ? String(log.timestamp).slice(11, 19) : '12:00:00'}
                  </span>
                  <span
                    className={`px-1.5 py-0.2 rounded text-[10px] font-bold shrink-0 ${
                      isErr
                        ? 'bg-rose-900/50 text-rose-300'
                        : isWarn
                        ? 'bg-amber-900/50 text-amber-300'
                        : 'bg-slate-800 text-slate-300'
                    }`}
                  >
                    {log.level}
                  </span>
                  <span className="text-purple-400 font-semibold text-[11px] shrink-0">[{log.service || 'commerce'}]</span>
                  <span className={`break-words ${isErr ? 'text-rose-200' : isWarn ? 'text-amber-200' : 'text-slate-300'}`}>
                    {log.message}
                  </span>
                </div>
              );
            })
          ) : (
            <p className="text-slate-500 italic py-4 text-center">No telemetry emitted yet. Add items to cart or checkout to observe live logs.</p>
          )}
        </div>
      </div>

      {/* Product Detail & Inventory Modal */}
      {selectedProduct && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Product Inventory Management"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl w-full max-w-md p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-100">{selectedProduct.name}</h3>
              <button type="button" onClick={() => setSelectedProduct(null)} className="text-slate-400 hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-400">{selectedProduct.description}</p>
            <div className="space-y-1.5 text-xs">
              <label className="block text-slate-300 font-medium">Available Inventory Stock</label>
              <input
                type="number"
                min={0}
                value={stockDraft}
                onChange={(e) => setStockDraft(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 font-mono"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-300 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSaveStock}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
              >
                Save Inventory
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Storefront Shopper Auth Modal */}
      {isAuthOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="NEXUS Commerce Authentication"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl w-full max-w-sm p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-100">NEXUS Commerce Account</h3>
              <button type="button" onClick={() => setIsAuthOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex gap-1 p-1 bg-slate-950 rounded-lg border border-slate-800 text-xs">
              <button
                type="button"
                onClick={() => setAuthTab('login')}
                className={`flex-1 py-1.5 rounded ${authTab === 'login' ? 'bg-indigo-600 text-white' : 'text-slate-400'}`}
              >
                <LogIn className="w-3 h-3 inline mr-1" /> Sign In
              </button>
              <button
                type="button"
                onClick={() => setAuthTab('register')}
                className={`flex-1 py-1.5 rounded ${authTab === 'register' ? 'bg-indigo-600 text-white' : 'text-slate-400'}`}
              >
                <UserPlus className="w-3 h-3 inline mr-1" /> Register
              </button>
            </div>
            <form onSubmit={handleCommerceAuth} className="space-y-3 text-xs">
              {authTab === 'register' && (
                <input
                  type="text"
                  value={authName}
                  onChange={(e) => setAuthName(e.target.value)}
                  placeholder="Full Name"
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100"
                />
              )}
              <input
                type="email"
                required
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                placeholder="shopper@example.org"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100"
              />
              <input
                type="password"
                required
                minLength={8}
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
                placeholder="Password (min 8 chars)"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100"
              />
              <button
                type="submit"
                className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
              >
                {authTab === 'login' ? 'Sign In to Storefront' : 'Create Shopper Account'}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
