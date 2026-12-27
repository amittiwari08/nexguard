export const count = (value: number) => value.toLocaleString("en-US");

export const percent = (share: number, digits = 1) =>
  `${(share * 100).toFixed(digits)}%`;

const utc = (options: Intl.DateTimeFormatOptions) => {
  const format = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", ...options });
  return (iso: string) => format.format(new Date(iso));
};

/** Recorded traffic is from 2015 and is shown in UTC. */
export const recordedTime = utc({ timeStyle: "medium" });
export const recordedMinute = utc({ hour: "2-digit", minute: "2-digit" });

/** Stored verdicts are shown in the reader's own time zone. */
export const localTime = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "medium",
  });
