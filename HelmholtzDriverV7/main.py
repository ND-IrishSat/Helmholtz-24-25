from cage_hardware import CageHardware
from Graph_GUI import GraphGui
from Mode_GUI import ModeGUI, RootGUI


def main() -> None:
    root_master = RootGUI()
    cage = CageHardware()

    try:
        graph_master = GraphGui(root_master.root, cage)
        mode_master = ModeGUI(root_master.root, cage, graphs=graph_master)

        root_master.root.mainloop()
    finally:
        # Guarantees serial ports and polling thread close even on unhandled errors
        cage.shutdown()


if __name__ == "__main__":
    main()