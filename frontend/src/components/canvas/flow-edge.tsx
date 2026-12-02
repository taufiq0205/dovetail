import { BaseEdge, getBezierPath, type Edge, type EdgeProps } from "@xyflow/react";

export type Route = "healthy" | "degraded" | "failed";

/** Routed edge: healthy routes carry a travelling dot, degraded and failed routes march (R11.2, R11.3). */
export function FlowEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  style,
  markerEnd,
  label,
  labelStyle,
  labelBgStyle,
  data,
}: EdgeProps<Edge<{ route?: Route }>>) {
  const [path, labelX, labelY] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  const route = data?.route;
  const delay = (id.length * 0.37) % 2; // stable de-sync of dots without randomness
  return (
    <g data-route={route}>
      <BaseEdge
        id={id}
        path={path}
        style={style}
        markerEnd={markerEnd}
        label={label}
        labelX={labelX}
        labelY={labelY}
        labelStyle={labelStyle}
        labelBgStyle={labelBgStyle}
        className={route && route !== "healthy" ? "edge-march" : undefined}
      />
      {route === "healthy" && (
        // SMIL ignores prefers-reduced-motion, so hide the dot with CSS.
        <circle r={2.25} className="fill-primary motion-reduce:hidden">
          <animateMotion dur="2.4s" begin={`${delay}s`} repeatCount="indefinite" path={path} />
        </circle>
      )}
    </g>
  );
}

export const edgeTypes = { flow: FlowEdge };
