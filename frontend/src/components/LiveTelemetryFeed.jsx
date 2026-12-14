import { Radio, Globe, ShieldAlert, ShieldCheck, Eye } from "lucide-react";

const SEV_STYLE = {
  critical: "badge-critical",
  high: "badge-high",
  medium: "badge-medium",
  low: "badge-low",
};

const NET_STYLE = {
  office: "text-[#16A34A] bg-[#F0FDF4] border-[#BBF7D0]",
  corp_vpn: "text-[#16A34A] bg-[#F0FDF4] border-[#BBF7D0]",
  residential: "text-[#475569] bg-[#F8FAFC] border-[#E2E8F0]",
  commercial_vpn: "text-[#D97706] bg-[#FFFBEB] border-[#FDE68A]",
  hosting: "text-[#D97706] bg-[#FFFBEB] border-[#FDE68A]",
  tor: "text-[#DC2626] bg-[#FEF2F2] border-[#FECACA]",
  unknown: "text-[#475569] bg-[#F8FAFC] border-[#E2E8F0]",
};

const formatClock = (iso) => {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
};

export default function LiveTelemetryFeed({ events = [], onSelect }) {
  return (
    <div className="card p-0 overflow-hidden">
      <div className="flex items-center justify-between px-5 py-4 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-2">
          <Radio size={15} className="text-[#2563EB]" />
          <div>
            <h3 className="text-[14px] font-semibold text-[#0F172A]">Live Telemetry Evaluations</h3>
            <p className="text-[12px] text-[#64748B] mt-0.5">
              Each client event scored in real time: behavioural ensemble × network / login context
            </p>
          </div>
        </div>
        <span className="badge-neutral text-[11px] tabular-nums">{events.length} recent</span>
      </div>

      {events.length === 0 ? (
        <div className="py-10 text-center text-[13px] text-[#94A3B8]">
          No live events yet — trigger a scenario from the Apex client portal (localhost:3000)
        </div>
      ) : (
        <ul className="divide-y divide-[#F1F5F9] max-h-[420px] overflow-y-auto">
          {events.map((ev) => {
            const net = ev.network_context;
            const Icon = ev.alert_triggered ? ShieldAlert : ev.severity === "medium" ? Eye : ShieldCheck;
            return (
              <li
                key={ev.id}
                onClick={() => onSelect?.(ev.user_id)}
                className="px-5 py-3 hover:bg-[#F8FAFC] cursor-pointer transition-colors"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <Icon
                    size={14}
                    className={
                      ev.alert_triggered ? "text-[#DC2626]" : ev.severity === "medium" ? "text-[#D97706]" : "text-[#16A34A]"
                    }
                  />
                  <span className="text-[13px] font-medium text-[#0F172A]">{ev.user_name}</span>
                  <span className="text-[11px] font-mono text-[#94A3B8]">{ev.action}</span>
                  {net && (
                    <span
                      className={`inline-flex items-center gap-1 text-[10.5px] font-medium border px-1.5 py-0.5 rounded ${
                        NET_STYLE[net.category] || NET_STYLE.unknown
                      }`}
                      title={net.ip}
                    >
                      <Globe size={10} />
                      {net.network_label} · {net.city}
                    </span>
                  )}
                  <span className="ml-auto flex items-center gap-2">
                    {net && (
                      <span className="text-[11px] text-[#64748B] tabular-nums">
                        behaviour {ev.behavioral_score} · network {net.network_risk} →
                      </span>
                    )}
                    <span className={`${SEV_STYLE[ev.severity] || "badge-neutral"} tabular-nums`}>
                      {ev.risk_score}
                    </span>
                    <span className="text-[11px] text-[#94A3B8] tabular-nums w-[72px] text-right">
                      {formatClock(ev.timestamp)}
                    </span>
                  </span>
                </div>
                {ev.drivers?.length > 0 && ev.drivers[0].weight !== "0%" && (
                  <div className="mt-1.5 flex flex-wrap gap-1.5 pl-[22px]">
                    {ev.drivers.slice(0, 4).map((d, i) => (
                      <span
                        key={i}
                        className="text-[11px] text-[#475569] bg-[#F1F5F9] rounded px-1.5 py-0.5"
                      >
                        {d.driver} <span className="font-semibold text-[#0F172A]">{d.weight}</span>
                      </span>
                    ))}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
