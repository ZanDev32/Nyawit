import { z } from "zod";
import { HostSchema, TlsSchema } from "@nyawit/modules/hosts";

export const AetheriaSchema = HostSchema.merge(TlsSchema).extend({
    pin_sha256: z.string().nullable().optional(),
    header_type: z.string().nullable().optional(),
});

export type AetheriaSchemaType = z.infer<typeof AetheriaSchema>;
