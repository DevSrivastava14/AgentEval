import { Slot } from "@radix-ui/react-slot"
import { cva } from "class-variance-authority"
import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "inline-flex items-center justify-center border border-ink bg-transparent px-4 py-2 font-mono text-[11px] tracking-[0.16em] text-ink uppercase transition-colors hover:bg-ink hover:text-paper focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:pointer-events-none disabled:opacity-40",
  {
    variants: {
      variant: {
        default: "",
        cobalt: "border-cobalt text-cobalt hover:bg-cobalt hover:text-paper",
        quiet: "border-line normal-case tracking-normal hover:border-ink",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
)

function Button({ className, variant, asChild = false, ...props }) {
  const Comp = asChild ? Slot : "button"
  return <Comp className={cn(buttonVariants({ variant }), className)} {...props} />
}

export { Button }
