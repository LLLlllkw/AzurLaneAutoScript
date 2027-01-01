"""
Automatically use tech boxes (T1/T2/T3 by default) in storage and convert
the equipment inside them into coins.

Since the game update on 2025.05.20, batch-using a tech box disassembles
its equipment automatically. StorageHandler._storage_use_one_box() already
handles BOX_AMOUNT_CONFIRM / BOX_ITEM_DISASSEMBLE / BOX_ITEM_RECONFIRM
popups, so this task only needs to keep calling _storage_use_box_execute()
until no boxes of the target rarity remain.
"""

from module.logger import logger
from module.storage.storage import MATERIAL_SCROLL, StorageFull, StorageHandler

RARITY_NAMES = {
    1: 'T1 white',
    2: 'T2 blue',
    3: 'T3 purple',
}


class TechBoxDisassemble(StorageHandler):
    MAX_ROUNDS_PER_RARITY = 200
    MAX_STORAGE_FULL_RETRIES = 3

    def _storage_use_box_execute(self, rarity=1, amount=10):
        """
        
        Args:
            rarity (int): 1/2/3 for T1/T2/T3
            amount (int): Maximum number of boxes to use in this call

        Returns:
            int: Approximate number of boxes used, not accurate

        Raises:
            StorageFull: If equipment storage is full

        Pages:
            in: page_storage, material, MATERIAL_CHECK
            out: page_storage, material, MATERIAL_CHECK
        """
        logger.hr('Use Box', level=2)
        used = 0

        if MATERIAL_SCROLL.appear(main=self):
            if rarity == 1:
                # T1 boxes are always at the bottom
                MATERIAL_SCROLL.set_bottom(main=self)
            else:
                MATERIAL_SCROLL.set_top(main=self)
            self.device.click_record_remove(MATERIAL_SCROLL.name)

            while 1:
                logger.hr('Use boxes in page')
                used += self._storage_use_box_in_page(
                    rarity=rarity, amount=max(amount - used, 0)
                )
                if used >= amount:
                    break
                before = MATERIAL_SCROLL.cal_position(self)
                if MATERIAL_SCROLL.at_bottom(main=self):
                    logger.info('Scroll bar reached end, stop')
                    break
                MATERIAL_SCROLL.next_page(main=self)
                after = MATERIAL_SCROLL.cal_position(self)
                if after > before + 0.005:
                    self.device.click_record_remove(MATERIAL_SCROLL.name)
                else:
                    logger.warning('Scroll bar did not advance, keep click record')
        else:
            logger.hr('Use boxes in page')
            used += self._storage_use_box_in_page(rarity=rarity, amount=amount)

        return used

    def _use_rarity_all(self, rarity, batch_size):
        """
        Open every tech box of `rarity` in storage.

        Args:
            rarity (int): 1/2/3 for T1/T2/T3
            batch_size (int): Boxes per batch, 1 to 100

        Returns:
            int: Approximate number of boxes opened and disassembled

        Pages:
            in: page_storage, material, MATERIAL_CHECK
            out: page_storage, material, MATERIAL_CHECK
        """
        name = RARITY_NAMES.get(rarity, f'T{rarity}')
        logger.hr(f'Tech box disassemble: {name}', level=2)

        total = 0
        full_retries = 0

        for _ in range(self.MAX_ROUNDS_PER_RARITY):
            self._storage_enter_material()
            self._wait_until_storage_stable()

            try:
                used = self._storage_use_box_execute(
                    rarity=rarity, amount=batch_size
                )
            except StorageFull:
                full_retries += 1
                if full_retries > self.MAX_STORAGE_FULL_RETRIES:
                    logger.warning(
                        'Equipment storage still full after retries, '
                        'please disassemble equipment manually'
                    )
                    break
                logger.warning(
                    f'Storage full while using {name} boxes, '
                    'disassemble common equipment to free space'
                )
                self._storage_enter_disassemble()
                freed = self._storage_disassemble_equipment_execute(
                    rarity=1, amount=40
                )
                if freed <= 0:
                    logger.warning(
                        'No common equipment available to disassemble, '
                        f'stop using {name} boxes'
                    )
                    break
                continue

            full_retries = 0
            if used <= 0:
                logger.info(f'No more {name} tech boxes in storage')
                break

            # Since 2025.05.20 the game auto-disassembles equipment from
            # opened boxes, so every box used equals one equipment disassembled.
            total += used
            logger.info(f'Used {used} {name} box(es), total {total}')

        logger.info(
            f'{name} finished, {total} box(es) opened and disassembled'
        )
        return total

    def run(self):
        """
        Run tech box disassemble for all enabled rarities.

        Pages:
            in: Any
            out: page_storage, material, MATERIAL_CHECK
        """
        rarities = []
        for rarity, key in [
            (1, 'UseT1'),
            (2, 'UseT2'),
            (3, 'UseT3'),
        ]:
            if getattr(self.config, f'TechBoxDisassemble_{key}', False):
                rarities.append(rarity)

        if not rarities:
            logger.warning(
                'No tech box rarity enabled in `TechBoxDisassemble` settings'
            )
            self.config.task_delay(success=True)
            return True

        batch_size = int(
            getattr(self.config, 'TechBoxDisassemble_BatchSize', 100) or 100
        )
        batch_size = max(1, min(batch_size, 100))

        self.ui_goto_storage()
        grand_total = 0
        for rarity in rarities:
            grand_total += self._use_rarity_all(
                rarity=rarity, batch_size=batch_size
            )

        logger.hr(
            f'Tech box disassemble finished, {grand_total} box(es) total',
            level=1,
        )
        self.config.task_delay(success=True)
        return True


if __name__ == '__main__':
    from module.config.config import AzurLaneConfig
    from module.device.device import Device

    cfg = AzurLaneConfig('alas', task='TechBoxDisassemble')
    dev = Device(config=cfg)
    TechBoxDisassemble(config=cfg, device=dev).run()
