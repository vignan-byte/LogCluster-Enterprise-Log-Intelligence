import React, { useState, useEffect } from 'react';
import {
  ShoppingCart,
  ShieldAlert,
  CreditCard,
  Package,
  CheckCircle,
  AlertTriangle,
  RotateCcw,
  Zap,
  Terminal,
  Database,
  ArrowRight,
  Plus,
  Minus,
  Trash2
} from 'lucide-react';
import { api } from '../services/api';

export const NexusCommercePage: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [cart, setCart] = useState<any>({ items: [], subtotal: 0, count: 0 });
  const [faults, setFaults] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [actionNotice, setActionNotice] = useState<string>('');
  const [checkoutStatus, setCheckoutStatus] = useState<any>(null);

  const loadCommerceData = async () => {
    try {
      const [prods, crt, flts, ords, recentLogs] = await Promise.all([
        api.getCommerceProducts().catch(() => []),
        api.getCommerceCart().catch(() => ({ items: [], subtotal: 0, count: 0 })),
        api.getCommerceFaults().catch(() => []),
        api.getCommerceOrders().catch(() => []),
        api.getLiveEvents(20).catch(() => [])
      ]);
      setProducts(prods || []);
      setCart(crt || { items: [], subtotal: 0, count: 0 });
      setFaults(flts || []);
      setOrders(ords || []);
      setLogs(recentLogs || []);
    } catch (err) {
      console.error('Failed to load commerce data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCommerceData();
    const interval = setInterval(loadCommerceData, 2500);
    return () => clearInterval(interval);
  }, []);

  const handleAddToCart = async (productId: string) => {
    try {
      const res = await api.addToCommerceCart(productId, 1);
      setActionNotice(res.message || 'Item added to cart');
      loadCommerceData();
    } catch (err: any) {
      setActionNotice(`Cart error: ${err.message}`);
    }
  };

  const handleRemoveFromCart = async (itemId: string) => {
    try {
      await api.removeFromCommerceCart(itemId);
      loadCommerceData();
    } catch (err: any) {
      setActionNotice(`Cart remove error: ${err.message}`);
    }
  };

  const handleCheckout = async () => {
    try {
      setCheckoutStatus('processing');
      const res = await api.checkoutCommerce('credit_card');
      setCheckoutStatus(res);
      setActionNotice(`Order placed: #${res.order_id} (${res.status})`);
      loadCommerceData();
    } catch (err: any) {
      setCheckoutStatus({ status: 'FAILED', message: err.message });
      setActionNotice(`Checkout failed: ${err.message}`);
    }
  };

  const handleToggleFault = async (faultType: string, currentActive: boolean) => {
    try {
      const nextActive = !currentActive;
      await api.setCommerceFault(faultType, nextActive, 1.0);
      setActionNotice(`Fault '${faultType}' set to ${nextActive ? 'ACTIVE' : 'INACTIVE'}`);
      loadCommerceData();
    } catch (err: any) {
      setActionNotice(`Fault toggle error: ${err.message}`);
    }
  };

  const handleResetFaults = async () => {
    try {
      await api.resetCommerceFaults();
      setActionNotice('All injected fault conditions reset to normal operational parameters.');
      loadCommerceData();
    } catch (err: any) {
      setActionNotice(`Reset error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-emerald-600/20 text-emerald-400 flex items-center justify-center font-bold">
            <Package className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">NEXUS Commerce — Live Operational Microservice</h1>
            <p className="text-xs text-slate-400">
              Autonomous production e-commerce store with independent SQLite storage, authentic microservice transactions, and fault injection.
            </p>
          </div>
        </div>

        <button
          onClick={handleResetFaults}
          className="flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-lg text-xs font-semibold transition"
        >
          <RotateCcw className="w-3.5 h-3.5 text-blue-400" />
          <span>Reset All Faults</span>
        </button>
      </div>

      {actionNotice && (
        <div className="bg-blue-900/30 border border-blue-500/30 text-blue-300 px-4 py-2 rounded-lg text-xs flex items-center justify-between">
          <span>{actionNotice}</span>
          <button onClick={() => setActionNotice('')} className="hover:text-white">✕</button>
        </div>
      )}

      {/* Controlled Fault Injection Deck */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-400" />
            Controlled Fault Injection Deck (Microservice Chaos Engine)
          </h2>
          <span className="text-xs text-slate-400">Toggle real backend failures in nexus_commerce.db</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
          {faults.map((f) => (
            <div
              key={f.fault_type}
              className={`p-3.5 rounded-lg border flex flex-col justify-between transition-all ${
                f.active
                  ? 'bg-rose-950/40 border-rose-500/50 shadow-lg shadow-rose-950/20'
                  : 'bg-slate-800/60 border-slate-700/60'
              }`}
            >
              <div>
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-bold text-white truncate">{f.fault_type.replace(/_/g, ' ')}</span>
                  <span className={`w-2 h-2 rounded-full ${f.active ? 'bg-rose-400 animate-ping' : 'bg-slate-600'}`} />
                </div>
                <p className="text-[11px] text-slate-400 mb-3">{f.description}</p>
              </div>

              <button
                onClick={() => handleToggleFault(f.fault_type, f.active)}
                className={`w-full py-1.5 px-3 rounded text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                  f.active
                    ? 'bg-rose-600 hover:bg-rose-500 text-white'
                    : 'bg-slate-700 hover:bg-slate-600 text-slate-200'
                }`}
              >
                {f.active ? (
                  <>
                    <AlertTriangle className="w-3.5 h-3.5" />
                    <span>Fault Injected (Active)</span>
                  </>
                ) : (
                  <>
                    <Zap className="w-3.5 h-3.5 text-amber-400" />
                    <span>Inject Fault</span>
                  </>
                )}
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Main Grid: Store Catalog & Live Cart */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Product Catalog (2 Cols) */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Enterprise Cloud Catalog</h2>
            <span className="text-xs text-slate-400">{products.length} Cloud Infrastructure Services</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {products.map((p) => (
              <div
                key={p.id}
                className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between hover:border-slate-700 transition"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-[10px] uppercase font-semibold text-blue-400 font-mono tracking-wider">
                        {p.sku}
                      </span>
                      <h3 className="text-sm font-bold text-white">{p.name}</h3>
                    </div>
                    <span className="text-base font-extrabold text-emerald-400">${p.price.toFixed(2)}</span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">{p.description}</p>
                  <div className="flex items-center gap-2 text-[11px] text-slate-500">
                    <span>Stock: <strong className={p.stock_quantity > 10 ? 'text-slate-300' : 'text-rose-400'}>{p.stock_quantity} units</strong></span>
                    <span>•</span>
                    <span className="text-slate-400 font-mono">service: order-service</span>
                  </div>
                </div>

                <div className="pt-4">
                  <button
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
        </div>

        {/* Live Shopping Cart & Checkout (1 Col) */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
              <ShoppingCart className="w-4 h-4 text-emerald-400" />
              Active User Cart
            </h2>
            <span className="text-xs text-slate-400">{cart.count} items</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4">
            {cart.items && cart.items.length > 0 ? (
              <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
                {cart.items.map((item: any) => (
                  <div
                    key={item.id}
                    className="p-3 bg-slate-800/60 border border-slate-700/60 rounded-lg flex items-center justify-between text-xs"
                  >
                    <div className="space-y-0.5">
                      <div className="font-semibold text-white">{item.product_name}</div>
                      <div className="text-slate-400 text-[11px]">
                        Qty: {item.quantity} × ${item.unit_price.toFixed(2)}
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-emerald-400">${item.total_price.toFixed(2)}</span>
                      <button
                        onClick={() => handleRemoveFromCart(item.id)}
                        className="text-slate-400 hover:text-rose-400 p-1"
                        title="Remove"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-8 text-center text-slate-500 text-xs">
                <ShoppingCart className="w-8 h-8 mx-auto mb-2 opacity-40" />
                <span>Your cart is empty. Add products from the catalog above.</span>
              </div>
            )}

            <div className="border-t border-slate-800 pt-3 space-y-2 text-xs">
              <div className="flex justify-between text-slate-400">
                <span>Subtotal</span>
                <span className="text-white font-semibold">${(cart.subtotal || 0).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-400">
                <span>Tax & Gateway Ingress</span>
                <span className="text-white font-semibold">$0.00</span>
              </div>
              <div className="flex justify-between text-sm font-bold text-white pt-1 border-t border-slate-800">
                <span>Total Amount</span>
                <span className="text-emerald-400">${(cart.subtotal || 0).toFixed(2)}</span>
              </div>
            </div>

            <button
              onClick={handleCheckout}
              disabled={!cart.items || cart.items.length === 0}
              className={`w-full py-2.5 px-4 rounded-lg text-xs font-bold transition flex items-center justify-center gap-2 ${
                cart.items && cart.items.length > 0
                  ? 'bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer'
                  : 'bg-slate-800 text-slate-500 cursor-not-allowed'
              }`}
            >
              <CreditCard className="w-4 h-4" />
              <span>Checkout & Process Order</span>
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
                {checkoutStatus.order_id && (
                  <div className="mt-1 font-mono text-[10px] text-slate-400">
                    Order Ref: #{checkoutStatus.order_id}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Operational Logs Terminal Output */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
            <Terminal className="w-4 h-4 text-blue-400" />
            Live Microservice Telemetry Stream (nexus_commerce.db → Ingest Buffer)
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
                  <span className="text-slate-500 select-none text-[10px]">
                    {log.timestamp ? log.timestamp.slice(11, 19) : '12:00:00'}
                  </span>
                  <span
                    className={`px-1.5 py-0.2 rounded text-[10px] font-bold ${
                      isErr
                        ? 'bg-rose-900/50 text-rose-300'
                        : isWarn
                        ? 'bg-amber-900/50 text-amber-300'
                        : 'bg-slate-800 text-slate-300'
                    }`}
                  >
                    {log.level}
                  </span>
                  <span className="text-purple-400 font-semibold text-[11px]">[{log.service || 'commerce'}]</span>
                  <span className={isErr ? 'text-rose-200' : isWarn ? 'text-amber-200' : 'text-slate-300'}>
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
    </div>
  );
};
