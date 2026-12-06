import type { ReactElement, ReactNode } from "react";
import { ResponsiveContainer } from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/Card";

export function ChartResponsiveBox({ children }: { children: ReactElement }) {
  return (
    <ResponsiveContainer
      width="100%"
      height="100%"
      minWidth={0}
      initialDimension={{ width: 640, height: 260 }}
    >
      {children}
    </ResponsiveContainer>
  );
}

export function ChartCard({
  title,
  description,
  actions,
  heightClass = "h-72",
  children,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  heightClass?: string;
  children: ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </CardHeader>
      <CardContent>
        <div className={`${heightClass} w-full min-w-0`}>{children}</div>
      </CardContent>
    </Card>
  );
}
