import { type FC } from "react";
import { BooleanPill } from "@nyawit/common/components";
import { useTranslation } from "react-i18next";
import { UserProp } from "@nyawit/modules/users";

export const UserActivatedPill: FC<UserProp> = ({ user }) => {
    const { t } = useTranslation();
    return (
        <BooleanPill
            active={user.activated}
            activeLabel={t('active')}
            inactiveLabel={t('inactive')}
        />
    )
}
