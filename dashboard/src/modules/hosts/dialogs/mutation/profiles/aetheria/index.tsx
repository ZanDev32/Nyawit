import { CommonFields } from "../../fields";
import { TlsFields } from "../../sections";
import { Accordion, ClearableTextField } from "@nyawit/common/components";
import { useTranslation } from "react-i18next";

export const AetheriaProfileFields = () => {
    const { t } = useTranslation();
    return (
        <div className="space-y-2">
            <CommonFields />
            <ClearableTextField name="pin_sha256" label="PIN SHA256" />
            <ClearableTextField name="header_type" label={t("page.hosts.obfs", "Obfs")} />
            <Accordion className="space-y-2" type="single" collapsible>
                <TlsFields />
            </Accordion>
        </div>
    );
};

export * from "./schema";
export * from "./default";
