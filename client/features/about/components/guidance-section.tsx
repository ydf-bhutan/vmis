import { Quote } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"

const guidance = [
  {
    role: "Founder",
    theme: "Inspiration",
    quote:
      "The future of the nation lies in the hands of our younger generation. It is crucial that we live up to our high expectations and ensure the continued wellbeing and security of the nation.",
    attribution: "His Majesty the Fourth Druk Gyalpo Jigme Singye Wangchuck",
  },
  {
    role: "President",
    theme: "Strength",
    quote:
      "The way we handle the development of youth will have a crucial bearing on every development goal that this nation has set collectively.",
    attribution: "Her Majesty Gyalyum Tshering Pem Wangchuck",
  },
  {
    role: "Vice President",
    theme: "Hope",
    quote:
      "Young people are partners and important stakeholders in ensuring that our future is in the hands of responsible and productive citizens.",
    attribution: "Her Royal Highness Ashi Chimi Yangzom Wangchuck",
  },
] as const

export function GuidanceSection() {
  return (
    <section className="relative overflow-hidden bg-[#fff7ec] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24">
      <div className="mx-auto w-full max-w-7xl">
        <div className="text-center">
          <p className="text-sm font-medium text-primary-text">
            Royal guidance
          </p>
          <h2 className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]">
            Words that guide us
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Reflections on young people and their role in Bhutan’s future.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {guidance.map((item) => (
            <Card
              key={item.role}
              className="gap-0 rounded-2xl border border-[#eadbc9] bg-white py-0 shadow-none ring-0"
            >
              <CardContent className="flex h-full flex-col p-6 sm:p-7">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <Badge variant="outline">{item.role}</Badge>
                    <p className="mt-3 text-sm font-semibold text-primary-text">
                      {item.theme}
                    </p>
                  </div>
                  <Quote aria-hidden="true" className="size-7 text-[#e9a47b]" />
                </div>
                <blockquote className="mt-5 flex flex-1 flex-col">
                  <p className="text-sm leading-7 text-[#40362d]">
                    “{item.quote}”
                  </p>
                  <footer className="mt-auto border-t border-[#eadbc9] pt-5 text-xs leading-5 text-[#625950]">
                    {item.attribution}
                  </footer>
                </blockquote>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
