import clsx from "clsx";
import { HTMLAttributes } from "react";

interface Props extends HTMLAttributes<HTMLDivElement> {
  elevated?: boolean;
  padded?: boolean;
}

export function Card({
  elevated = false,
  padded = true,
  className,
  ...rest
}: Props) {
  return (
    <div
      className={clsx(
        elevated ? "card-elev" : "card",
        padded && "p-5",
        className
      )}
      {...rest}
    />
  );
}
