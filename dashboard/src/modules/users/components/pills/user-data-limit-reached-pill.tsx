import { type FC } from "react";
import { BooleanPill } from "@nyawit/common/components";
import { useTranslation } from "react-i18next";
import { UserProp } from "@nyawit/modules/users";

export const UserDataLimitReachedPill: FC<UserProp> = ({ user }) => {
    const { t } = useTranslation();
    return (
        <BooleanPill
            active={!user.data_limit_reached}
            activeLabel={t('left')}
            inactiveLabel={t('reached')}
        />
    )
}
